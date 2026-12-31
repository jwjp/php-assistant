# php-assistant

그래픽카드 없는 PC에서 오프라인으로 돌아가는 PHP 도우미입니다. 작은 공개 모델에 공식 문서를 찾아 함께 읽혀 답합니다. 지금은 CodeIgniter 4(CI4)를 지원하고, Laravel은 평가 문제만 있습니다.

## 사용

Python 3.12 이상, git, [Ollama](https://ollama.com/)가 필요합니다. 추가 패키지는 없습니다.

```
ollama pull gemma4:e2b-it-qat    # 답변 모델 (4.3GB)
ollama pull bge-m3               # 검색 모델 (1.2GB)
python fetch_docs.py             # 공식 문서를 data/에 받기
python search.py ci4             # 검색 색인 만들기 (CPU로 15분쯤, 한 번만)
python assistant.py "라우트 그룹은 어떻게 만들어?"
```

질문을 영어로 옮긴 뒤 단어 검색(BM25)과 의미 검색(bge-m3)을 합쳐 문서 조각 6개를 찾고, 이를 모델에 함께 줍니다. 답이 틀릴 수 있으므로 함께 표시되는 문서를 확인하세요.

## 평가

```
python -m eval.evaluate gemma4:e2b-it-qat --questions ci4 --docs 6
python -m eval.evaluate gemma4:e2b-it-qat --limit 5   # 문서 없이, 빠른 확인
python -m eval.evaluate                               # 저장된 답안 다시 채점
python -m eval.retrieval ci4                          # 검색만 평가
```

채점은 정규식으로 하므로 새 모델을 평가하면 `eval/answers/`의 답안을 직접 읽어 확인하세요.

2026-12-31, Intel Core Ultra 5 225(10코어), 메모리 32GB, 모델마다 한 번 실행.

| 모델 | 문서 | CI4 (50) | CI4 새 문제 (20) | Laravel (10) | CI4 답변 시간 |
|---|---|---|---|---|---|
| `gemma4:e2b-it-qat` | 있음 | **45** | **17** | - | 6.4초 |
| `gemma4:e2b-it-qat` | 없음 | 16 | 10 | 8 | 2.4초 |
| `qwen3.5:4b` | 있음 | 43 | - | - | 20.9초 |
| `qwen3.5:4b` | 없음 | 12 | - | 9 | 6.9초 |
| `qwen3.5:2b-q4_K_M` | 없음 | 3 | - | 5 | 4.4초 |

검색 방식은 50문제를 보며 골랐으므로 그 점수는 실제보다 높을 수 있습니다. 새 문제(`ci4_check`)는 검색을 완성한 뒤에 만들었습니다. 이 문제로는 조정하지 마세요. 두 세트 모두 답이 문서에 있는 짧은 질문이며, 긴 코드 작성이나 디버깅은 평가하지 않았습니다.

## 문제 추가

`eval/questions/`에 모범 답안과 문서 근거를 함께 적고 검사를 실행합니다.

```
python -m unittest discover tests
```

## 문서 라이선스

CodeIgniter 4와 Laravel 문서는 모두 MIT 라이선스입니다. 이 저장소에는 넣지 않고 `fetch_docs.py`가 고정된 버전을 받습니다.
