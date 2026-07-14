import sys
print(f"Python: {sys.version}\n")

libs = ["sqlmodel", "selenium", "black", "flake8", "pytest", "streamlit", "plotly", "numba", "numpy"]

for lib in libs:
    try:
        mod = __import__(lib)
        version = getattr(mod, "__version__", "OK (sin __version__ visible)")
        print(f"✅ {lib}: {version}")
    except ImportError as e:
        print(f"❌ {lib}: NO instalado ({e})")