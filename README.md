# php-assistant

English | [한국어](README.ko.md)

An offline assistant for CodeIgniter 4 and Laravel that runs on an ordinary PC without a graphics card. A small open model answers your question after reading the matching parts of the official documentation, and links the pages it used.

- **Private:** questions never leave your computer.
- **Current:** answers follow the CodeIgniter 4.7 and Laravel 13 documentation, not what the model remembers.
- **Small:** about 6 GB of downloads and no Python packages to install.

## Setup

You need Python 3.12 or newer and [Ollama](https://ollama.com/). The two models use about 5 GB of memory while they answer.

```
git clone https://github.com/jwjp/php-assistant.git
cd php-assistant
ollama pull gemma4:e2b-it-qat    # answers, 4.3 GB
ollama pull bge-m3               # search, 1.2 GB
python index_file.py             # prebuilt search index, 19 MB
```

## Use

In the browser, at http://127.0.0.1:8080:

```
python server.py
```

In the terminal:

```
python assistant.py "How do I group routes under admin?"
python assistant.py --framework laravel --explain "How do I retry a failed job?"
```

By default you get only the command or the shortest code. `--explain`, or the checkbox in the browser, asks for complete code with an explanation. That takes about two minutes, and the code usually needs fixing (see below). You can ask in English or Korean.

If a message is not a question about the framework, the assistant asks what you want to know. The model is small and does make mistakes. Check answers against the linked pages.

## How well it works

Correct answers from `gemma4:e2b-it-qat` with and without the documentation, measured on 2026-12-31 on an Intel Core Ultra 5 225 with 32 GB of memory. Each question was asked once, in Korean.

| Questions | Model only | With documentation |
|---|---|---|
| CodeIgniter 4 (50) | 16 | **46** |
| CodeIgniter 4, unseen (20) | 10 | **18** |
| Laravel (50) | 32 | **44** |

A short answer takes 6 to 9 seconds. These are short questions whose answer is in the documentation. The search was tuned on the first set, so its score is likely optimistic; the unseen set was written afterwards.

**Longer code is not reliable yet.** Of 12 tasks such as a REST controller, a login filter or a queued job, only 3 answers looked usable as written when read by hand; none were run. Typical faults are a missing setting, routes that do not match the form, or an invented method. `qwen3.5:4b` failed all three of the tasks it was given.

`qwen3.5:4b` scored 43 on the first set with documentation but took 21 seconds per answer. `--model` selects another Ollama model.

## How it works

1. The documentation is split into about 4,700 chunks along its headings.
2. The model turns the question into a short English search sentence.
3. A word search (BM25) and a meaning search (`bge-m3`) are combined to pick six chunks.
4. The model answers from those chunks.

To build the index yourself, which takes about an hour on a CPU:

```
python fetch_docs.py
python search.py ci4
python search.py laravel
```

## Development

```
python fetch_docs.py                                                   # needed once
python -m unittest discover tests
python -m eval.evaluate gemma4:e2b-it-qat --questions laravel --docs 6
python -m eval.evaluate                                                # grade saved answers again
```

Questions are in `eval/questions/`, each with a reference answer and the sentence in the documentation that supports it. Grading uses regular expressions, so read `eval/answers/` before you trust a new score. This matters most for the `_tasks` sets, where broken code can still match every pattern. Do not tune anything on `ci4_check`.

## License

[MIT](LICENSE). The CodeIgniter and Laravel documentation is also MIT licensed; the prebuilt index contains its text and both licenses. The models have their own licenses. This project is not affiliated with CodeIgniter or Laravel.
