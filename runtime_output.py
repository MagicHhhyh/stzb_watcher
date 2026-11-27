"""抓包输出不能因游戏文本超出 Windows 控制台字符集而中断采集。"""
import builtins
import sys


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
        except (AttributeError, OSError, ValueError):
            pass


def safe_print(*args, **kwargs):
    try:
        builtins.print(*args, **kwargs)
    except UnicodeEncodeError:
        stream = kwargs.get('file') or sys.stdout
        encoding = getattr(stream, 'encoding', None) or 'ascii'
        converted = [str(value).encode(encoding, errors='backslashreplace').decode(encoding) for value in args]
        builtins.print(*converted, **kwargs)
