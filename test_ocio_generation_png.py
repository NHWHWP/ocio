"""Synthetic PNG parser evidence; no model or physical-device inference."""
import base64
import struct
import unittest
import zlib
from ocio_generation_png import canonical_png, decode_png, PNG_MAX_BYTES, RESULT_BODY_MAX_BYTES,SIGNATURE
from ocio_errors import RelayError


def chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def png(raw=None, color=6, extra=b'', compressed=None, width=512, height=512):
    if raw is None:raw=(b'\x00'+bytes([23,45,67,255] if color==6 else [23,45,67])*512)*512
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,color,0,0,0))+extra+chunk(b'IDAT',zlib.compress(raw) if compressed is None else compressed)+chunk(b'IEND',b'')


class GenerationPNGTests(unittest.TestCase):
    def reject(self,data):
        with self.assertRaises(RelayError) as caught:canonical_png(data)
        self.assertEqual(caught.exception.code,'INVALID_GENERATION_PNG')

    def test_canonical_rgb_rgba_strips_metadata_and_roundtrips(self):
        for color in (2,6):
            clean=canonical_png(png(color=color))
            self.assertEqual(clean,canonical_png(png(color=color,extra=chunk(b'tEXt',b'private\x00discard'))))
            self.assertEqual(canonical_png(clean),clean)
            self.assertEqual(decode_png(base64.b64encode(clean).decode()),clean)

    def test_valid_high_detail_browser_png_with_4096_byte_idat_chunks_is_accepted(self):
        import random
        pixels=random.Random(434).randbytes(512*512*4)
        raw=b''.join(b'\0'+pixels[row*2048:(row+1)*2048] for row in range(512));compressed=zlib.compress(raw)
        data=SIGNATURE+chunk(b'IHDR',struct.pack('>IIBBBBB',512,512,8,6,0,0,0))+b''.join(chunk(b'IDAT',compressed[offset:offset+4096]) for offset in range(0,len(compressed),4096))+chunk(b'IEND',b'')
        self.assertGreater(len(compressed)//4096,128)
        self.assertEqual(canonical_png(data),canonical_png(png(raw=raw)))

    def test_excessive_chunk_work_is_still_bounded(self):
        self.reject(png(extra=chunk(b'tEXt',b'')*4096))

    def test_exact_limits_and_base64_rejection(self):
        self.assertEqual((PNG_MAX_BYTES,RESULT_BODY_MAX_BYTES),(1572864,2228224))
        for value in ('!!!','A'*2097153,123,'Zg==\n'):
            with self.subTest(value_type=type(value)),self.assertRaises(RelayError):decode_png(value)
        self.reject(b'\x89PNG\r\n\x1a\n'+b'x'*PNG_MAX_BYTES)

    def test_crc_shape_truncation_trailing_and_critical_chunks(self):
        data=png()
        for bad in (data[:-1],data+b'x',data[:30]+bytes([data[30]^1])+data[31:],png(width=511),png(color=0),png(extra=chunk(b'EVIL',b''))):
            with self.subTest(size=len(bad)):self.reject(bad)

    def test_zlib_bomb_concatenated_incomplete_and_bad_filters(self):
        raw=(b'\x00'+b'x'*2048)*512
        for compressed in (zlib.compress(raw+b'x'),zlib.compress(raw)+zlib.compress(b'x'),zlib.compress(raw)[:-2]):
            self.reject(png(compressed=compressed))
        self.reject(png(raw=b'\x05'+raw[1:]))

    def test_chunk_order_count_animation_and_header_constraints(self):
        data=png();header=data[8:33];idat=data[33:-12];iend=data[-12:]
        for bad in (data[:8]+header+header+idat+iend,
                    data[:8]+idat+header+iend,
                    data[:8]+header+iend,
                    png(extra=chunk(b'acTL',struct.pack('>II',1,0))),
                    png(extra=chunk(b'tEXt',b'')*4096),
                    data[:8]+header+idat+chunk(b'tEXt',b'')+idat+iend):
            self.reject(bad)
        for depth,color,compression,filtering,interlace in ((16,6,0,0,0),(8,3,0,0,0),(8,6,1,0,0),(8,6,0,1,0),(8,6,0,0,1)):
            bad=data[:8]+chunk(b'IHDR',struct.pack('>IIBBBBB',512,512,depth,color,compression,filtering,interlace))+idat+iend
            self.reject(bad)

    def test_all_filters_decode_to_same_pixels(self):
        # Constant RGB pixels: independent encoders for Up/Sub/Average/Paeth.
        stride=1536;plain=bytes([23,45,67])*512;expected=canonical_png(png(color=2))
        for kind in range(5):
            rows=[];previous=bytes(stride)
            for _ in range(512):
                filtered=bytearray()
                for i,value in enumerate(plain):
                    a=plain[i-3] if i>=3 else 0;b=previous[i];c=previous[i-3] if i>=3 else 0
                    if kind==0:predict=0
                    elif kind==1:predict=a
                    elif kind==2:predict=b
                    elif kind==3:predict=(a+b)//2
                    else:
                        p=a+b-c;dist=[abs(p-a),abs(p-b),abs(p-c)];predict=(a,b,c)[dist.index(min(dist))]
                    filtered.append((value-predict)&255)
                rows.append(bytes([kind])+filtered);previous=plain
            self.assertEqual(canonical_png(png(raw=b''.join(rows),color=2)),expected)


if __name__=='__main__':unittest.main()
