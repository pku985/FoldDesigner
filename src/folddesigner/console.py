"""终端输出：把标准输出和标准错误统一成 UTF-8。

命令行输出含中文。输出被重定向到文件或管道时，Python 用的是本地代码页
（英文版 Windows 是 cp1252），遇到中文会抛 ``UnicodeEncodeError`` 直接崩掉。
统一写成 UTF-8 既不会崩，重定向出来的文件也和 ``examples/`` 里存的一致。
直接连着终端时，Windows 控制台本来就按 Unicode 写，不受影响。
"""

from __future__ import annotations

import sys


def force_utf8_output() -> None:
    """把 ``sys.stdout`` 和 ``sys.stderr`` 改成 UTF-8。

    流被替换成没有 ``reconfigure`` 的对象时（比如测试里的 ``io.StringIO``）
    什么都不做；流已经关闭或不支持重设编码时也保持原样。
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            continue
