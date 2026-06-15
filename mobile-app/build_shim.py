#!/usr/bin/env python3
"""Build java.net.http shim: compile in shim.net.http, rename to java.net.http."""
import glob
import os
import struct
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SHIM_SRC = os.path.join(ROOT, "shim-src")
OUTPUT_JAR = os.path.join(ROOT, "libs", "java-net-http-shim.jar")
BUILD_DIR = os.path.join(ROOT, "shim-build")
ANDROID_HOME = os.environ.get("ANDROID_HOME") or os.path.expanduser("~/AppData/Local/Android/Sdk")
ANDROID_JAR = os.path.join(ANDROID_HOME, "platforms", "android-34", "android.jar")


def patch_constant_pool(data):
    """Replace shim/net/http/ -> java/net/http/ in class file constant pool."""
    if len(data) < 10 or data[:4] != b'\xCA\xFE\xBA\xBE':
        return data, False

    pos = 8
    cp_count = struct.unpack_from('>H', data, pos)[0]
    pos += 2

    entries = [None]
    i = 1
    while i < cp_count:
        if pos >= len(data):
            break
        tag = data[pos]
        pos += 1
        if tag == 1:  # Utf8
            length = struct.unpack_from('>H', data, pos)[0]
            value = data[pos + 2:pos + 2 + length]
            entries.append((tag, value))
            pos += 2 + length
        elif tag in (7, 8, 16, 19, 20):
            entries.append((tag, data[pos:pos + 2]))
            pos += 2
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            entries.append((tag, data[pos:pos + 4]))
            pos += 4
        elif tag in (5, 6):
            entries.append((tag, data[pos:pos + 8]))
            pos += 8
            entries.append(None)
            i += 1
        elif tag == 15:
            entries.append((tag, data[pos:pos + 3]))
            pos += 3
        else:
            return data, False
        i += 1

    modified = False
    for idx, entry in enumerate(entries):
        if entry is None or entry[0] != 1:
            continue
        text = entry[1].decode('utf-8', errors='replace')
        if 'shim/net/http/' in text:
            entries[idx] = (1, text.replace('shim/net/http/', 'java/net/http/').encode('utf-8'))
            modified = True

    if not modified:
        return data, False

    out = bytearray(data[:8])
    out += struct.pack('>H', cp_count)
    for entry in entries:
        if entry is None:
            continue
        tag, value = entry
        out += bytes([tag])
        if tag == 1:
            out += struct.pack('>H', len(value))
            out += value
        elif tag in (7, 8, 16, 19, 20):
            out += value
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            out += value
        elif tag in (5, 6):
            out += value
        elif tag == 15:
            out += value
    out += data[pos:]
    return bytes(out), True


def find_jars():
    cache = os.path.expanduser("~/.gradle/caches/modules-2/files-2.1")
    jars = []
    # OkHttp
    for path in glob.glob(os.path.join(cache, "com.squareup.okhttp3/okhttp/**/*.jar"), recursive=True):
        if "4.12.0" in path:
            jars.append(path); break
    # Okio (may be okio or okio-jvm)
    for path in glob.glob(os.path.join(cache, "com.squareup.okio/**/*.jar"), recursive=True):
        if "3.6.0" in path:
            jars.append(path); break
    # Kotlin stdlib (needed by OkHttp 4.x)
    for path in glob.glob(os.path.join(cache, "org.jetbrains.kotlin/kotlin-stdlib/**/*.jar"), recursive=True):
        if "1.9." in path or "2.0." in path:
            jars.append(path); break
    return jars


def main():
    os.makedirs(BUILD_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUTPUT_JAR), exist_ok=True)

    # Find OkHttp + Okio + Kotlin JARs
    jars = find_jars()
    if not jars:
        print("ERROR: Required JARs not found in Gradle cache")
        sys.exit(1)
    print(f"  Found {len(jars)} JARs")

    classpath = os.pathsep.join([ANDROID_JAR] + jars)
    if not os.path.exists(ANDROID_JAR):
        print(f"ERROR: android.jar not found at {ANDROID_JAR}")
        sys.exit(1)

    # Compile
    print(f"Compiling shim classes...")
    print(f"  classpath: {classpath}")
    result = subprocess.run(
        ["javac", "-source", "11", "-target", "11", "-classpath", classpath,
         "-d", BUILD_DIR, "-sourcepath", SHIM_SRC] +
        glob.glob(os.path.join(SHIM_SRC, "shim", "net", "http", "*.java")),
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"COMPILE ERROR:\n{result.stdout}\n{result.stderr}")
        sys.exit(1)
    print("  Compiled successfully")

    # Rename shim/net/http/ -> java/net/http/ and package into JAR
    patched_count = 0
    with zipfile.ZipFile(OUTPUT_JAR, 'w', zipfile.ZIP_DEFLATED) as zout:
        for root, dirs, files in os.walk(BUILD_DIR):
            for fname in files:
                if not fname.endswith('.class'):
                    continue
                fpath = os.path.join(root, fname)
                rel_path = os.path.relpath(fpath, BUILD_DIR).replace(os.sep, '/')

                with open(fpath, 'rb') as f:
                    data = f.read()

                data, was_patched = patch_constant_pool(data)
                if was_patched:
                    patched_count += 1

                # Rename path: shim/net/http/ -> java/net/http/
                new_rel_path = rel_path.replace('shim/net/http/', 'java/net/http/')
                zout.writestr(new_rel_path, data)

    print(f"  Patched {patched_count} class files")
    print(f"  Output: {OUTPUT_JAR}")
    print("Done!")


if __name__ == '__main__':
    main()
