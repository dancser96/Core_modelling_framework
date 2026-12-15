"""Compatibility shims, applied on package import before anything imports pyspark or flaml (T1).

`import flaml` pulls in `pyspark.pandas`, which up to PySpark 3.5.8 still uses `np.NaN`, removed
in NumPy 2.0 (checked on 3.5.8, 2026-12-15). `np.NaN` was always `np.nan`, so restoring the alias
is safe.
"""

import numpy as np

if not hasattr(np, "NaN"):
    np.NaN = np.nan
