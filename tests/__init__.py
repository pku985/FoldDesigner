"""让 ``python -m unittest discover -s tests`` 在项目根目录下直接可用。

作用只是把 ``src/`` 加进模块搜索路径，这样测试不需要安装本项目。
"""

import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
