# php-assistant

[English](README.md) | 한국어

그래픽카드 없는 일반 PC에서 오프라인으로 돌아가는 CodeIgniter 4·Laravel 도우미입니다. 작은 공개 모델이 공식 문서에서 관련 부분을 찾아 읽고 답하며, 참고한 페이지를 함께 보여 줍니다.

- **비공개:** 질문이 컴퓨터 밖으로 나가지 않습니다.
- **최신:** 모델의 기억이 아니라 CodeIgniter 4.7과 Laravel 13 문서를 따릅니다.
- **가벼움:** 내려받는 용량은 약 6GB이고, 설치할 Python 패키지가 없습니다.

## 설치

Python 3.12 이상과 [Ollama](https://ollama.com/)가 필요합니다. 답하는 동안 두 모델이 메모리를 약 5GB 씁니다.

```
git clone https://github.com/jwjp/php-assistant.git
cd php-assistant
ollama pull gemma4:e2b-it-qat    # 답변 모델, 4.3GB
ollama pull bge-m3               # 검색 모델, 1.2GB
python index_file.py             # 미리 만든 검색 색인, 19MB
```

## 사용

브라우저에서 쓰려면 아래 명령을 실행하고 http://127.0.0.1:8080 을 엽니다.

```
python server.py
```

터미널에서 쓰려면:

```
python assistant.py "admin으로 라우트를 묶는 방법은?"
python assistant.py --framework laravel --explain "실패한 작업을 재시도하려면?"
```

기본으로는 명령어나 가장 짧은 코드만 답합니다. `--explain`을 붙이거나 브라우저에서 "전체 코드와 설명"을 켜면 전체 코드와 설명을 줍니다. 2분쯤 걸리고, 코드는 대개 고쳐야 합니다(아래 성능 참고). 질문은 영어와 한국어로 할 수 있습니다.

프레임워크에 대한 질문이 아니면 무엇이 궁금한지 되묻습니다. 작은 모델이라 틀릴 때가 있습니다. 함께 표시되는 문서에서 확인하세요.

## 성능

`gemma4:e2b-it-qat`이 문서 없이, 그리고 문서와 함께 답했을 때의 정답 수입니다. 2026-12-31에 Intel Core Ultra 5 225, 메모리 32GB에서 문제마다 한 번씩 한국어로 물었습니다.

| 문제 | 모델만 | 문서와 함께 |
|---|---|---|
| CodeIgniter 4 (50) | 16 | **46** |
| CodeIgniter 4 새 문제 (20) | 10 | **18** |
| Laravel (50) | 32 | **44** |

짧은 답은 6~9초 걸립니다. 모두 답이 문서에 있는 짧은 질문입니다. 검색 방식은 첫 번째 세트를 보며 골랐으므로 그 점수는 실제보다 높을 수 있고, 새 문제는 그 뒤에 만들었습니다.

**긴 코드는 아직 믿을 수 없습니다.** REST 컨트롤러, 로그인 필터, 큐 작업 같은 과제 12개의 답을 직접 읽어 보니, 그대로 쓸 만한 것은 3개뿐이었습니다(실행해 보지는 않음). 설정이 빠지거나, 라우트와 폼 주소가 맞지 않거나, 없는 메서드를 쓰는 경우가 많습니다. `qwen3.5:4b`도 시켜 본 과제 3개를 모두 틀렸습니다.

`qwen3.5:4b`는 첫 번째 세트에서 문서와 함께 43점이었지만 답 하나에 21초가 걸렸습니다. `--model`로 다른 Ollama 모델을 고를 수 있습니다.

## 동작 방식

1. 문서를 제목 단위로 약 4,700개 조각으로 나눕니다.
2. 모델이 질문을 짧은 영어 검색 문장으로 바꿉니다.
3. 단어 검색(BM25)과 의미 검색(`bge-m3`)을 합쳐 조각 6개를 고릅니다.
4. 모델이 그 조각을 읽고 답합니다.

색인을 직접 만들 수도 있습니다. CPU로 한 시간쯤 걸립니다.

```
python fetch_docs.py
python search.py ci4
python search.py laravel
```

## 개발

```
python fetch_docs.py                                                   # 한 번만
python -m unittest discover tests
python -m eval.evaluate gemma4:e2b-it-qat --questions laravel --docs 6
python -m eval.evaluate                                                # 저장된 답안 다시 채점
```

문제는 `eval/questions/`에 있으며, 문제마다 모범 답안과 근거가 되는 문서 문장이 있습니다. 채점은 정규식으로 하므로 새 점수를 믿기 전에 `eval/answers/`를 읽어 보세요. 특히 `_tasks` 과제는 동작하지 않는 코드도 모든 규칙을 통과할 수 있습니다. `ci4_check`로는 아무것도 조정하지 마세요.

## 라이선스

[MIT](LICENSE)입니다. CodeIgniter와 Laravel 문서도 MIT 라이선스이며, 미리 만든 색인에는 문서 본문과 두 라이선스가 들어 있습니다. 모델에는 각각의 라이선스가 적용됩니다. 이 프로젝트는 CodeIgniter, Laravel과 관련이 없습니다.
