# php-assistant

그래픽카드 없는 PC에서 오프라인으로 돌아가는 PHP 도우미를 만드는 프로젝트입니다. CodeIgniter 4(CI4)부터 시작해 Laravel로 넓힐 계획이며, 지금은 작은 공개 모델이 두 프레임워크를 얼마나 아는지 재는 평가 도구만 있습니다.

## 평가

Python 3.11 이상, git, [Ollama](https://ollama.com/)가 필요합니다. 추가 패키지는 없습니다.

```
ollama pull gemma4:e2b-it-qat
python -m eval.evaluate gemma4:e2b-it-qat            # 전체 60문제
python -m eval.evaluate gemma4:e2b-it-qat --limit 5  # 빠른 확인
python -m eval.evaluate                              # 저장된 답안 다시 채점
```

답안은 `eval/answers/`에 저장됩니다. 채점은 정규식으로 하므로 새 모델을 평가하면 답안을 직접 읽어 확인하세요.

### 문서 없이 모델만 사용한 결과

2026-12-31, Intel Core Ultra 5 225(10코어), 메모리 32GB, 모델마다 한 번 실행.

| 모델 | 크기 | CI4 | Laravel | CI4 답변 시간 |
|---|---|---|---|---|
| `gemma4:e2b-it-qat` | 4.3GB | 16/50 | 8/10 | 2.4초 |
| `qwen3.5:4b` | 3.3GB | 12/50 | 9/10 | 6.9초 |
| `qwen3.5:2b-q4_K_M` | 1.9GB | 3/50 | 5/10 | 4.4초 |

Laravel 문제는 10개뿐이고 난이도를 맞추지 않았으므로 CI4 점수와 엄밀하게 비교할 수 없습니다.

## 문제 추가

`eval/questions/`에 모범 답안과 문서 근거를 함께 적고 검사를 실행합니다.

```
python fetch_docs.py                  # 공식 문서를 data/에 받기
python -m unittest discover tests
```

## 문서 라이선스

CodeIgniter 4와 Laravel 문서는 모두 MIT 라이선스입니다. 이 저장소에는 넣지 않고 `fetch_docs.py`가 고정된 버전을 받습니다.
