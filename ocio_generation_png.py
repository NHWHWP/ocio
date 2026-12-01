"""Bounded 512px PNG decoding/canonicalization using only the Python stdlib."""
import base64
import binascii
import struct
import zlib
from ocio_errors import RelayError

PNG_MAX_BYTES=1_572_864
PNG_BASE64_MAX_CHARS=2_097_152
RESULT_BODY_MAX_BYTES=2_228_224
PNG_MAX_SCANLINE_BYTES=1_049_088
PNG_MAX_CHUNKS=4096
SIGNATURE=b'\x89PNG\r\n\x1a\n'


def _invalid():
    raise RelayError(400,'INVALID_GENERATION_PNG')


def _chunk(kind,data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def decode_png(value):
    """Validate and normalize a Base64-encoded PNG."""
    if not isinstance(value,str) or not 1<=len(value)<=PNG_BASE64_MAX_CHARS:_invalid()
    try:data=base64.b64decode(value,validate=True)
    except (ValueError,binascii.Error):_invalid()
    return canonical_png(data)


def canonical_png(data):
    if not isinstance(data,bytes) or not 8<len(data)<=PNG_MAX_BYTES or not data.startswith(SIGNATURE):_invalid()
    offset=8;header=None;parts=[];seen_idat=False;idat_ended=False;ended=False;count=0
    while offset<len(data):
        count+=1
        # Chromium emits 4 KiB IDAT chunks; detailed 512px images exceed 128.
        # Keep an independent finite parser-work cap plus the unchanged byte,
        # pixel, CRC and bounded decompression limits.
        if count>PNG_MAX_CHUNKS or offset+12>len(data):_invalid()
        size=struct.unpack_from('>I',data,offset)[0];kind=data[offset+4:offset+8];end=offset+12+size
        if end>len(data) or len(kind)!=4 or any(not (65<=b<=90 or 97<=b<=122) for b in kind) or kind[2]&32:_invalid()
        payload=data[offset+8:offset+8+size]
        if zlib.crc32(kind+payload)&0xffffffff!=struct.unpack_from('>I',data,end-4)[0]:_invalid()
        if header is None and kind!=b'IHDR':_invalid()
        if kind==b'IHDR':
            if header is not None or size!=13:_invalid()
            width,height,depth,color,compression,filtering,interlace=struct.unpack('>IIBBBBB',payload)
            if (width,height,depth,compression,filtering,interlace)!=(512,512,8,0,0,0) or color not in (2,6):_invalid()
            header=payload;channels=3 if color==2 else 4
        elif kind==b'IDAT':
            if idat_ended:_invalid()
            seen_idat=True;parts.append(payload)
        elif kind==b'IEND':
            if size or not seen_idat or end!=len(data):_invalid()
            ended=True;break
        else:
            # No palette/unknown critical chunks or APNG animation. Ancillary
            # metadata is CRC-checked and discarded without interpreting it.
            if not kind[0]&32 or kind in (b'acTL',b'fcTL',b'fdAT'):_invalid()
            if seen_idat:idat_ended=True
        offset=end
    if not ended:_invalid()
    stride=512*channels;expected=(stride+1)*512
    try:
        decoder=zlib.decompressobj()
        raw=decoder.decompress(b''.join(parts),expected+1)
        if len(raw)!=expected or not decoder.eof or decoder.unconsumed_tail or decoder.unused_data:_invalid()
    except zlib.error:_invalid()
    canonical=bytearray();previous=bytearray(stride)
    for start in range(0,expected,stride+1):
        kind=raw[start]
        if kind>4:_invalid()
        row=bytearray(raw[start+1:start+stride+1])
        if kind:
            for i in range(stride):
                a=row[i-channels] if i>=channels else 0;b=previous[i];c=previous[i-channels] if i>=channels else 0
                if kind==1:predict=a
                elif kind==2:predict=b
                elif kind==3:predict=(a+b)//2
                else:
                    p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
                    predict=a if pa<=pb and pa<=pc else b if pb<=pc else c
                row[i]=(row[i]+predict)&255
        canonical.append(0);canonical.extend(row);previous=row
    result=SIGNATURE+_chunk(b'IHDR',header)+_chunk(b'IDAT',zlib.compress(canonical,6))+_chunk(b'IEND',b'')
    if len(result)>PNG_MAX_BYTES:_invalid()
    return result
