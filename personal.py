"""内存文档检索。依赖 numpy；PDF 另需 pypdf>=6.5（建议最新安全版）。
所有返回字段均为不可信纯文本；调用方不得将其作为命令、模板或系统指令。
"""
import io
import json
import os
from pathlib import PureWindowsPath
import re
import subprocess
import sys
import unicodedata

MAX_BYTES = 2 * 1024**2
MAX_PAGES = 50
MAX_CHARS = 100_000
MAX_CHUNKS = 300
CHUNK_SIZE = 450
PDF_STREAM_LIMIT = 4 * 1024**2
PDF_MEMORY = 384 * 1024**2


def _limit_worker():
    # Bound even resources decoded internally by pypdf (fonts, XObjects, xref).
    if os.name != 'nt':
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (PDF_MEMORY, PDF_MEMORY))
        return
    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [('times', c.c_int64 * 2), ('flags', w.DWORD),
                    ('working_set', c.c_size_t * 2), ('active', w.DWORD),
                    ('affinity', c.c_size_t), ('priority', w.DWORD), ('schedule', w.DWORD)]

    class Extended(c.Structure):
        _fields_ = [('basic', Basic), ('io', c.c_uint64 * 6),
                    ('process_memory', c.c_size_t), ('rest', c.c_size_t * 3)]

    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.restype = w.HANDLE
    job = w.HANDLE(kernel.CreateJobObjectW(None, None))
    limits = Extended()
    limits.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    limits.process_memory = PDF_MEMORY
    if not (job and kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits))
            and kernel.AssignProcessToJobObject(job, w.HANDLE(-1))):
        raise OSError('PDF memory limit unavailable')
    # Job handle stays open until this short-lived worker exits.


def _pdf_pages(raw):
    from pypdf import PdfReader, filters
    # Disable the optional external decoder and its temporary files in this worker.
    filters.JBIG2DEC_BINARY = None
    filters.ZLIB_MAX_OUTPUT_LENGTH = PDF_STREAM_LIMIT
    reader = PdfReader(io.BytesIO(raw), strict=True)
    if reader.is_encrypted:
        return '不支持加密 PDF'
    if len(reader.pages) > MAX_PAGES:
        return 'PDF 页数超过限制'
    pages = []
    total = 0
    for page in reader.pages:
        if page.get('/Contents') is not None:
            contents = page['/Contents']
            size = 0
            for ref in contents if isinstance(contents, list) else [contents]:
                size += len(ref.get_object().get_data())
                if size > PDF_STREAM_LIMIT:
                    return 'PDF 页面资源超过限制'
        text = page.extract_text() or ''
        total += len(text)
        if total > MAX_CHARS:
            return '文档字符数超过限制'
        pages.append(text)
    if not any(s.strip() for s in pages):
        return 'PDF 无可提取文字，可能是扫描件，请先进行 OCR'
    return pages


def _worker():
    try:
        _limit_worker()
        result = _pdf_pages(sys.stdin.buffer.read(MAX_BYTES + 1))
    except ImportError:
        result = 'PDF 解析需要 pypdf>=6.5'
    except MemoryError:
        result = 'PDF 资源超过限制'
    except Exception:
        result = 'PDF 无法解析或资源超过限制'
    sys.stdout.buffer.write(json.dumps(result).encode('ascii'))


def _read_pdf(raw):
    if not raw.startswith(b'%PDF-'):
        raise ValueError('无效 PDF')
    try:
        output = subprocess.run([sys.executable, '-B', '-E', os.path.abspath(__file__), '--pdf'],
                                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=10, check=True)
        result = json.loads(output.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError('PDF 解析失败或资源超限') from exc
    if isinstance(result, str):
        raise ValueError(result)
    return result


def _decode(raw):
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if '\x00' in text:
            raise ValueError('不支持二进制文件')
        return text
    raise ValueError('需要 UTF-8 或 GB18030 编码')


def _paragraphs(text):
    block = ''
    start = end = 0
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if block and (not line or len(block) + 1 + len(line) > CHUNK_SIZE):
            yield start, end, block
            block = ''
        if not line:
            continue
        while len(line) > CHUNK_SIZE:
            part = line[:CHUNK_SIZE]
            if part.strip():
                yield number, number, part
            line = line[CHUNK_SIZE:]
        if not block:
            start = number
        end = number
        block = block + '\n' + line if block else line
    if block:
        yield start, end, block


def parse_document(filename: str, raw: bytes) -> list[dict]:
    name = PureWindowsPath(filename).name
    ext = PureWindowsPath(name).suffix.lower()
    if ext not in ('.txt', '.md', '.pdf') or any(unicodedata.category(c) in ('Cc', 'Cf') for c in name):
        raise ValueError('请提供有效的 TXT、MD 或 PDF 文件名')
    if len(raw) > MAX_BYTES:
        raise ValueError('文件超过 2 MiB')
    pages = _read_pdf(raw) if ext == '.pdf' else [_decode(raw)]
    if sum(map(len, pages)) > MAX_CHARS:
        raise ValueError('文档字符数超过限制')
    chunks = []
    for page, text in enumerate(pages, 1):
        for first, last, block in _paragraphs(text):
            if len(chunks) >= MAX_CHUNKS:
                raise ValueError('文档切块数超过限制')
            lines = str(first) if first == last else f'{first}-{last}'
            loc = f'第{page}页' if ext == '.pdf' else f'第{lines}行'
            chunks.append(dict(id=f'U{len(chunks)+1:03d}', title=PureWindowsPath(name).stem,
                               text=block, source=f'{name} {loc}'))
    if not chunks:
        raise ValueError('文档没有可用文字')
    return chunks


def _terms(text):
    text = unicodedata.normalize('NFKC', text).casefold()
    words, chars = set(), set()
    for token in re.findall(r'[a-z0-9_]+|[\u3400-\u9fff]+', text):
        if token.isascii():
            words.add(token)
        else:
            chars.update(token)
            words.update(token[i:i+2] for i in range(len(token)-1))
    return words, chars


def rank_document(question: str, chunks: list[dict], encoder) -> list[dict]:
    """以中文双字词、英文词和单字覆盖率初筛，再用本地归一化向量重排。"""
    import numpy as np
    query = re.sub(r'请问|如何|怎么|什么|是否|多少|哪些|的|吗|呢', ' ', question.strip())
    words, chars = _terms(query)
    if not chunks or not (words or chars):
        return []
    candidates = []
    for chunk in chunks:
        terms, letters = _terms(chunk['text'])
        hits = words & terms
        overlap = len(chars & letters) / max(1, len(chars))
        if not hits and (words or not overlap):
            continue
        coverage = len(hits) / len(words) if words else overlap
        lexical = .75 * coverage + .25 * overlap if chars else coverage
        if lexical >= .15:
            candidates.append((lexical, chunk))
    candidates.sort(key=lambda item: -item[0])
    candidates = candidates[:16]
    if not candidates:
        return []
    vectors = np.asarray(encoder.encode([question] + [c['text'] for _, c in candidates]))
    results = []
    for (lexical, chunk), similarity in zip(candidates, vectors[1:] @ vectors[0]):
        score = .45 * lexical + .55 * float(similarity)
        if score >= .48 and similarity >= .30:
            results.append(dict(chunk, score=score))
    return sorted(results, key=lambda c: -c['score'])[:3]


if __name__ == '__main__' and sys.argv[1:] == ['--pdf']:
    _worker()
