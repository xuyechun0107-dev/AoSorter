"""Build the Android debug APK or run the launcher tests. Requires Python 3.10+."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED


ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
TESTS = BUILD / "tests"
ANDROID = "{http://schemas.android.com/apk/res/android}"
EXE = ".exe" if os.name == "nt" else ""


def run(*args, **kwargs):
    subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def home(name):
    if not os.environ.get(name):
        raise SystemExit(f"Set {name} first. See android/README.md.")
    return Path(os.environ[name]).expanduser().resolve()


def jdk(tool):
    return home("JAVA_HOME") / "bin" / (tool + EXE)


def platform():
    return home("ANDROID_HOME") / "platforms" / "android-35" / "android.jar"


def compile_java(out, libraries, sources):
    out.mkdir(parents=True, exist_ok=True)
    run(jdk("javac"), "-J-Duser.language=en", "-encoding", "UTF-8", "--release", "8", "-classpath",
        os.pathsep.join(map(str, libraries)), "-d", out, *sorted(sources))


def sign_debug(tools, aligned, output):
    # A separate development key for this checkout. Never use it for distribution.
    key = BUILD / "debug.keystore"
    if not key.exists():
        run(jdk("keytool"), "-J-Duser.language=en", "-genkeypair", "-keystore", key, "-alias", "androiddebugkey",
            "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-dname", "CN=Android Debug,O=Android,C=US", "-storepass", "android", "-keypass", "android")
    signer = (jdk("java"), "-jar", tools / "lib" / "apksigner.jar")
    signed = aligned.with_name("signed.apk")
    run(*signer, "sign", "--ks", key, "--ks-pass", "pass:android", "--v4-signing-enabled",
        "false", "--out", signed, aligned)
    run(*signer, "verify", "--verbose", signed)
    run(tools / ("zipalign" + EXE), "-c", "4", signed)
    signed.replace(output)


def build(tmp):
    tools = home("ANDROID_HOME") / "build-tools" / "35.0.0"
    aapt = tools / ("aapt2" + EXE)
    manifest = ET.parse(ROOT / "AndroidManifest.xml").getroot()
    version = manifest.attrib[ANDROID + "versionName"]
    minimum = manifest.find("uses-sdk").attrib[ANDROID + "minSdkVersion"]
    base, aligned = tmp / "base.apk", tmp / "aligned.apk"
    # Avoid passing a non-ASCII workspace prefix to aapt2 on Windows when possible.
    framework = platform()
    if os.name == "nt" and framework.drive == ROOT.drive:
        framework = os.path.relpath(framework, ROOT)
    # A source build has its own signing identity. Keep it entirely offline.
    for permission in manifest.findall("uses-permission"):
        if permission.get(ANDROID + "name") in {"android.permission.INTERNET", "android.permission.REQUEST_INSTALL_PACKAGES"}:
            manifest.remove(permission)
    ET.register_namespace("android", ANDROID[1:-1])
    ET.ElementTree(manifest).write(tmp / "AndroidManifest.xml", encoding="utf-8")
    run(aapt, "compile", "--dir", "res", "-o", tmp / "res.zip")
    run(aapt, "link", "-o", base, "-I", framework, "--manifest", tmp / "AndroidManifest.xml",
        "-A", "assets", tmp / "res.zip")
    compile_java(tmp / "classes", [platform()], (ROOT / "src").glob("*.java"))
    run(jdk("jar"), "cf", tmp / "code.jar", "-C", tmp / "classes", ".")
    run(jdk("java"), "-cp", tools / "lib" / "d8.jar", "com.android.tools.r8.D8",
        "--min-api", minimum, "--lib", platform(), "--output", tmp, tmp / "code.jar")
    with ZipFile(base, "a", compression=ZIP_DEFLATED) as apk:
        apk.write(tmp / "classes.dex", "classes.dex")
        apk.write(ROOT.parent / "LICENSE", "assets/LICENSE")
    run(tools / ("zipalign" + EXE), "4", base, aligned)
    output = BUILD / f"AoSorter-Home-{version}-debug.apk"
    sign_debug(tools, aligned, output)
    print(output, hashlib.sha256(output.read_bytes()).hexdigest())


def test(tmp):
    if not (TESTS / "android-json.jar").is_file() or not (TESTS / "ui").is_dir():
        raise SystemExit("Prepare test libraries first: mvn -f tests/pom.xml generate-test-resources")
    classes = tmp / "model"
    json_jar = TESTS / "android-json.jar"
    models = ["AppClassifier", "Layout", "Board", "Arrangement", "Palette"]
    suites = sorted((ROOT / "tests").glob("*Test.java"))
    compile_java(classes, [json_jar], [ROOT / "src" / (name + ".java") for name in models] + suites)
    for suite in suites:
        run(jdk("java"), "-Dfile.encoding=UTF-8", "-ea", "-cp", os.pathsep.join(map(str, [classes, json_jar])),
            "com.aosorter.home." + suite.stem)

    deps = TESTS / "ui"
    for aar in deps.glob("*.aar"):
        with ZipFile(aar) as archive, archive.open("classes.jar") as jar, aar.with_suffix(".jar").open("wb") as out:
            shutil.copyfileobj(jar, out)
    classes = tmp / "ui"
    compile_java(classes, [platform(), deps / "*"],
                 [*(ROOT / "src").glob("*.java"), *(ROOT / "tests" / "ui").glob("*.java")])
    # Robolectric's ParcelFileDescriptor shadow needs access to FileDescriptor on JDK 17.
    run(jdk("java"), "--add-opens=java.base/java.io=ALL-UNNAMED", "-Dfile.encoding=UTF-8", "-Duser.language=en", "-Drobolectric.offline=true",
        f"-Drobolectric.dependency.dir={TESTS}", "-cp", os.pathsep.join(map(str, [classes, deps / "*", platform()])),
        "org.junit.runner.JUnitCore", "com.aosorter.home.TouchTest", "com.aosorter.home.UpdateTest",
        "com.aosorter.home.SetupTest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "test"], nargs="?", default="build")
    options = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=BUILD) as work:
        if options.action == "test":
            test(Path(work))
        else:
            build(Path(work))
