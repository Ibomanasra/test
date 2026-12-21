"""يبني نسخة المتصفح من MEME (Streamlit عبر stlite/Pyodide – بدون تثبيت Python).

الاستخدام:
    python web/build_web.py [مجلد_الإخراج]

الناتج (أنواع ملفات نصية/خطوط فقط، صالحة للاستضافة الثابتة):
    index.html                 صفحة الإقلاع
    bundle/manifest.json       قائمة الحزم
    bundle/app.json            ملفات البرنامج النصية {المسار: المحتوى}
    bundle/lib-N.json          مكتبات Python النقية غير الموجودة في Pyodide (مفكوكة من wheels الرسمية)
    fonts/*.ttf                الخطوط

NumPy/SciPy/pandas/scikit-learn/Matplotlib تُحمَّل من توزيعة Pyodide الرسمية (CDN).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "web" / "dist"
SITE = "/lib/python3.14/site-packages/"

# مكتبات نقية (py3-none-any) غير موجودة في Pyodide، مع تبعيات Streamlit الناقصة
PURE_WHEELS = ["plotly==7.2.0", "openpyxl==3.1.5", "et_xmlfile==2.0.0", "fpdf2==2.9.0",
               "defusedxml==0.7.1", "arabic-reshaper==3.1.0", "python-bidi==0.4.2",
               "itsdangerous==2.2.0", "python-multipart==0.0.37"]
# أجزاء من plotly لا يحتاجها Streamlit (حزم JavaScript للـ Jupyter، بيانات أمثلة مضغوطة)
SKIP_PARTS = (".data/", "plotly/labextension/", "plotly/package_data/datasets/", "package_data/widgetbundle.js",
              "package_data/plotly.min.js", "_figurewidget.py",
              "/RECORD", "color_profiles/")
INCLUDE_DIRS = ["core", "processes", "ai", "visualization", "database", "reports", "ui", "data", ".streamlit", "assets/brand"]
TEXT_SUFFIX = {".py", ".csv", ".toml", ".json", ".txt", ".md", ".js", ".svg"}
CHUNK = 7_000_000


def app_files() -> dict[str, str]:
    files = {"app.py": (ROOT / "app.py").read_text(encoding="utf-8")}
    for d in INCLUDE_DIRS:
        for f in sorted((ROOT / d).rglob("*")):
            if f.is_file() and f.suffix in TEXT_SUFFIX and "__pycache__" not in f.parts:
                files[f.relative_to(ROOT).as_posix()] = f.read_text(encoding="utf-8")
    return files


def lib_files(wheel_dir: Path) -> dict[str, str]:
    files = {}
    for w in sorted(wheel_dir.glob("*.whl")):
        with zipfile.ZipFile(w) as z:
            for info in z.infolist():
                name = info.filename
                if info.is_dir() or any(p in name for p in SKIP_PARTS):
                    continue
                try:
                    files[SITE + name] = z.read(info).decode("utf-8")
                except UnicodeDecodeError:
                    print("skip binary", name)
    return files


def write_chunks(files: dict[str, str], prefix: str, out: Path) -> list[str]:
    names, cur, size = [], {}, 0
    for k, v in files.items():
        if cur and size + len(v) > CHUNK:
            names.append(_dump(cur, f"{prefix}-{len(names)}.json", out))
            cur, size = {}, 0
        cur[k] = v
        size += len(v)
    if cur:
        names.append(_dump(cur, f"{prefix}-{len(names)}.json", out))
    return names


def _dump(d, name, out):
    (out / name).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return name


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "bundle").mkdir(parents=True)
    (OUT / "fonts").mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.check_call([sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:",
                               "--python-version", "3.14", "--platform", "any", "-q", "-d", tmp, *PURE_WHEELS])
        libs = lib_files(Path(tmp))
    bundles = [_dump(app_files(), "app.json", OUT / "bundle")]
    bundles += write_chunks(libs, "lib", OUT / "bundle")
    fonts = []
    for f in sorted((ROOT / "assets" / "fonts").glob("*.ttf")):
        if "Amiri" in f.name:
            continue
        shutil.copy(f, OUT / "fonts" / f.name)
        fonts.append(f.name)
    manifest = {"bundles": bundles, "fonts": fonts,
                "sizes": {b: (OUT / "bundle" / b).stat().st_size for b in bundles}}
    (OUT / "bundle" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    sys.path.insert(0, str(ROOT))
    from visualization import fx
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    page = (page.replace("/*INTRO_CSS*/", fx.INTRO_CSS).replace("<!--INTRO_HTML-->", fx.intro_markup(status=True))
            .replace("/*INTRO_JS*/", fx.SCENE_JS + fx.INTRO_JS))
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
