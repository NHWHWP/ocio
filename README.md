# OCIO

OCIO의 이미지 생성 작업에 사용하는 Python 유틸리티입니다.

- `ocio_image_prompt_plan.py`는 여러 장의 이미지를 요청할 때 영어 프롬프트 작성 지시문을 만들고, 응답의 개수와 형식, 중복 여부를 검사합니다.
- `ocio_generation_png.py`는 512 × 512 RGB·RGBA PNG의 형식과 크기를 검사하고, 텍스트 등 부가 메타데이터를 제거한 PNG를 반환합니다.

## 사용 예시

```python
from ocio_image_prompt_plan import parse_supplier_plan, planning_instruction

instruction = planning_instruction('달빛 아래 정원', count=1)
prompts = parse_supplier_plan('["A quiet garden under moonlight."]', count=1)
```

`planning_instruction`은 모델에 전달할 문자열을 만듭니다. 예시의 `parse_supplier_plan`에는 모델 응답 대신 샘플 문자열을 넣었습니다.

## 테스트

Python 3.9 이상에서 별도 패키지 설치 없이 실행할 수 있습니다.

```sh
python3 -m unittest discover -v
```
