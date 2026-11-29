# 교통규범이해 기말고사 노트 · 문제

도로교통법(제2조 21의3 ~ 벌칙) + 교통사고처리특례법 기말 범위 공부용 사이트.

- **노트**: 조문별 원문. 굵게·밑줄·빨간 글씨·손밑줄 강조를 그대로 살림. 작은 글씨 조문은 제목만, 표는 이미지 + 강조된 부분.
- **빈칸**: 교수님 주력 유형(원문 문장 빈칸). 강조 빈칸 / 허 찌르기(숫자·주체·위임·이상이하·의무 표현 무작위) / 안 푼 문장 / 틀린 것만 / 조문 제목.
- **문제**: 손필기·강조·※ 토론 질문 기반 객관식, 서술형(모범답안·채점 키워드), 헷갈리는 짝.
- **진도**: 기기별 기록, 맥↔폰 진도 코드로 옮기기.

## 다시 만들기

```bash
python3 tools/extract.py "<PDF 폴더>" content/notes.json
python3 tools/render_pages.py "<PDF 폴더>" content/notes.json docs/img
python3 tools/build.py
```

- `content/questions/*.json`: 예상문제 원본 (형식은 `tools/build.py`의 `build_questions` 참고)
- `docs/`: 배포되는 사이트 (GitHub Pages 소스 폴더)
