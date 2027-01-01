"""答辩前只读检查；不导入应用、加载模型或执行安装脚本。"""
import json
import re
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ('faq-comparison', 'dialogues', 'multidoc', 'profiles', 'states',
           'long-context', 'ablation', 'adaptive', 'support', 'attribution')
GROUPS = (
    (True, '启动入口', ('start.bat', 'run.py', 'app.py', 'index.html'), '从项目副本恢复启动文件'),
    (True, '基础数据与索引', ('data/docs.jsonl', 'data/index.json', 'data/vectors.npz'),
     '恢复同一批数据和索引，或提前依次运行 make_data.py、indexer.py'),
    (True, 'BGE', ('runtime/bge/model_quantized.onnx', 'runtime/bge/vocab.txt'), '恢复 setup_bge.py 对应的本地资源'),
    (True, 'CPU 模型', ('runtime/qwen.gguf', 'runtime/llama-server.exe'), '恢复 setup_model.py 对应的完整 CPU 运行包（含 DLL）'),
    (False, '重排', ('runtime/reranker/model_quantized.onnx', 'runtime/reranker/tokenizer.json'), '恢复 setup_v6.py 对应资源，否则使用快速模式'),
    (False, '4B Vulkan', ('runtime/v5/qwen4.gguf', 'runtime/v5/llama-server.exe'), '恢复 setup_v5.py 对应运行包，否则使用 CPU'),
    (False, '扩展语料', tuple('resources/' + name + '.jsonl' for name in
                         ('defense', 'guide', 'learn', 'campus', 'campus_plus', 'public_v11')), '恢复项目配套语料'),
    (False, '实验看板', ('dashboard.html',) + tuple('results/' + name + '.json' for name in RESULTS), '从备份恢复看板和首测结果，缺失可能导致整页无法加载'),
    (False, '演示样本', ('examples/备份计划.txt', 'examples/日志规范.md'), '从项目副本恢复两个示例文档'),
)


def usable(path):
    try:
        if not path.is_file():
            return False
        if path.parent.name == 'results' and path.suffix == '.json':
            return bool(json.loads(path.read_text(encoding='utf-8')))
        with path.open('rb') as stream:
            return bool(stream.read(1))
    except (OSError, ValueError):
        return False


def dependency_issues(root, version):
    # 只处理本项目的数值版本约束，不把未知格式当成通过。
    lines = (root / 'requirements.txt').read_text(encoding='utf-8-sig').splitlines()
    issues = []
    seen = False
    for line in lines:
        spec = line.partition('#')[0].strip()
        if not spec:
            continue
        seen = True
        match = re.fullmatch(r'([\w.-]+)((?:==|>=|<)\d+(?:\.\d+)*(?:,(?:==|>=|<)\d+(?:\.\d+)*)*)', spec)
        if not match:
            issues.append('无法核对 ' + spec)
            continue
        name, limits = match.groups()
        try:
            actual = version(name)
        except ModuleNotFoundError:
            issues.append('未安装 ' + spec)
            continue
        for constraint in limits.split(','):
            op = constraint.rstrip('0123456789.')
            target = constraint[len(op):]
            if not re.fullmatch(r'\d+(?:\.\d+)*', actual or ''):
                issues.append(f'{spec}（本机 {actual}，请人工核对）')
                break
            current = tuple(map(int, actual.split('.')))
            wanted = tuple(map(int, target.split('.')))
            if not {'==': current == wanted, '>=': current >= wanted, '<': current < wanted}[op]:
                issues.append(f'{spec}（本机 {actual}）')
                break
    return issues if seen else ['依赖清单为空']


def port_free(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(('127.0.0.1', port))
        return True
    except OSError:
        return False


def check(root=ROOT):
    print('CyberRAG 答辩预检（只读，不下载、不启动服务）')
    failures = 0

    def report(required, label, problems, remedy):
        nonlocal failures
        level = '必要' if required else '可选'
        if problems:
            failures += int(required)
            print(f'[{level}·异常] {label}：' + '；'.join(problems))
            print('  建议：' + remedy)
        else:
            print(f'[{level}·通过] {label}')

    report(True, 'Python ' + sys.version.split()[0], [] if sys.version_info >= (3, 10) else ['版本过低'], '切换至 Python 3.10.9 或兼容环境')
    print('解释器：', sys.executable)
    try:
        from importlib.metadata import distributions, version
        # hybrid.py prepends runtime/vendor before loading the two BGE packages.
        vendor=root/'runtime'/'vendor'
        local={d.metadata['Name'].lower():d.version for d in distributions(path=[str(vendor)])
               if d.metadata['Name'] and d.metadata['Name'].lower() in ('onnxruntime','tokenizers')
               and (vendor/d.metadata['Name'].lower()/'__init__.py').is_file()}
        if local:
            print('BGE 项目依赖：',local)
        issues = dependency_issues(root, lambda name: local.get(name) or version(name))
    except (ImportError, OSError, ValueError):
        issues = ['无法读取 requirements.txt 或包元数据']
    report(True, '依赖版本', issues, '在上述解释器环境提前按 requirements.txt 备齐依赖')
    for required, label, paths, remedy in GROUPS:
        report(required, label, [p for p in paths if not usable(root / p)], remedy)
    for port in (8765, 18089):
        report(True, f'127.0.0.1:{port}', [] if port_free(port) else ['端口被占用或无法绑定'], '关闭旧演示或本机占用程序，检查端口权限后重试')
    print(f'必要项有 {failures} 组异常，暂不启动。' if failures else '必要项通过。可选项异常不阻止启动。')
    return int(bool(failures))


if __name__ == '__main__':
    status = check()
    if not status and sys.argv[1:] == ['--batch']:
        print('按 Y 调用 start.bat，按 N 退出。启动前请勿移动资源，原启动脚本在资源缺失时会自动下载。')
    sys.exit(status)
