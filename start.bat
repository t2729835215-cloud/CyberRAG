@echo off
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist data\docs.jsonl ("%PY%" -X utf8=0 make_data.py || goto fail)
if not exist data\vectors.npz ("%PY%" -X utf8=0 indexer.py || goto fail)
if not exist runtime\qwen.gguf ("%PY%" -S setup_model.py || goto fail)
if not exist runtime\bge\model_quantized.onnx ("%PY%" -S setup_bge.py || goto fail)
if not exist runtime\bge\vocab.txt ("%PY%" -S setup_bge.py || goto fail)
echo When ready, open http://127.0.0.1:8765
"%PY%" -X utf8=0 run.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check README.md and runtime\server.log
pause
