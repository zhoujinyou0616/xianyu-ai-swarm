#!/usr/bin/env python3
"""Patch Ziti SDK JARs: replace java/net/http/ -> j$/net/http/ in constant pool."""
import struct
import zipfile
import sys
import os
import urllib.request

ZITI_VERSION = "0.27.2"
BASE_URL = "https://repo1.maven.org/maven2/org/openziti"
JARS = [
    (f"ziti/{ZITI_VERSION}/ziti-{ZITI_VERSION}.jar", f"ziti-patched-{ZITI_VERSION}.jar"),
    (f"edge-api/{ZITI_VERSION}/edge-api-{ZITI_VERSION}.jar", f"edge-api-patched-{ZITI_VERSION}.jar"),
]
LIBS_DIR = os.path.join(os.path.dirname(__file__), "libs")


def patch_constant_pool(data):
    """Rewrite java/net/http/ -> j$/net/http/ in class file constant pool."""
    if len(data) < 10 or data[:4] != b'\xCA\xFE\xBA\xBE':
        return data, False

    pos = 8  # skip magic + minor/major version
    cp_count = struct.unpack_from('>H', data, pos)[0]
    pos += 2

    # Parse constant pool entries
    entries = [None]  # index 0 unused
    i = 1
    while i < cp_count:
        tag = data[pos]
        pos += 1

        if tag == 1:  # CONSTANT_Utf8
            length = struct.unpack_from('>H', data, pos)[0]
            value = data[pos + 2:pos + 2 + length]
            entries.append(('utf8', value))
            pos += 2 + length
        elif tag == 7:  # CONSTANT_Class
            entries.append(('class', data[pos:pos + 2]))
            pos += 2
        elif tag == 8:  # CONSTANT_String
            entries.append(('string', data[pos:pos + 2]))
            pos += 2
        elif tag == 9:  # CONSTANT_Fieldref
            entries.append(('fieldref', data[pos:pos + 4]))
            pos += 4
        elif tag == 10:  # CONSTANT_Methodref
            entries.append(('methodref', data[pos:pos + 4]))
            pos += 4
        elif tag == 11:  # CONSTANT_InterfaceMethodref
            entries.append(('ifmethodref', data[pos:pos + 4]))
            pos += 4
        elif tag == 12:  # CONSTANT_NameAndType
            entries.append(('nameandtype', data[pos:pos + 4]))
            pos += 4
        elif tag == 15:  # CONSTANT_MethodHandle
            entries.append(('methodhandle', data[pos:pos + 3]))
            pos += 3
        elif tag == 16:  # CONSTANT_MethodType
            entries.append(('methodtype', data[pos:pos + 2]))
            pos += 2
        elif tag == 17:  # CONSTANT_Dynamic
            entries.append(('dynamic', data[pos:pos + 4]))
            pos += 4
        elif tag == 18:  # CONSTANT_InvokeDynamic
            entries.append(('invokedynamic', data[pos:pos + 4]))
            pos += 4
        elif tag == 19:  # CONSTANT_Module
            entries.append(('module', data[pos:pos + 2]))
            pos += 2
        elif tag == 20:  # CONSTANT_Package
            entries.append(('package', data[pos:pos + 2]))
            pos += 2
        elif tag == 3:  # CONSTANT_Integer
            entries.append(('integer', data[pos:pos + 4]))
            pos += 4
        elif tag == 4:  # CONSTANT_Float
            entries.append(('float', data[pos:pos + 4]))
            pos += 4
        elif tag == 5:  # CONSTANT_Long
            entries.append(('long', data[pos:pos + 8]))
            pos += 8
            entries.append(None)  # takes 2 slots
            i += 1
        elif tag == 6:  # CONSTANT_Double
            entries.append(('double', data[pos:pos + 8]))
            pos += 8
            entries.append(None)  # takes 2 slots
            i += 1
        else:
            print(f"  WARNING: unknown tag {tag} at entry {i}")
            return data, False

        i += 1

    # Replace java/net/http/ -> j$/net/http/ in Utf8 entries
    modified = False
    for idx, entry in enumerate(entries):
        if entry is None:
            continue
        kind, value = entry
        if kind == 'utf8':
            text = value.decode('utf-8', errors='replace')
            if 'java/net/http/' in text:
                new_text = text.replace('java/net/http/', 'j$/net/http/')
                entries[idx] = ('utf8', new_text.encode('utf-8'))
                modified = True

    if not modified:
        return data, False

    # Rebuild constant pool
    out = bytearray(data[:8])  # magic + version
    out += struct.pack('>H', cp_count)

    for entry in entries:
        if entry is None:
            continue
        kind, value = entry
        if kind == 'utf8':
            out += b'\x01'
            out += struct.pack('>H', len(value))
            out += value
        elif kind == 'class':
            out += b'\x07' + value
        elif kind == 'string':
            out += b'\x08' + value
        elif kind == 'fieldref':
            out += b'\x09' + value
        elif kind == 'methodref':
            out += b'\x0A' + value
        elif kind == 'ifmethodref':
            out += b'\x0B' + value
        elif kind == 'nameandtype':
            out += b'\x0C' + value
        elif kind == 'methodhandle':
            out += b'\x0F' + value
        elif kind == 'methodtype':
            out += b'\x10' + value
        elif kind == 'dynamic':
            out += b'\x11' + value
        elif kind == 'invokedynamic':
            out += b'\x12' + value
        elif kind == 'module':
            out += b'\x13' + value
        elif kind == 'package':
            out += b'\x14' + value
        elif kind == 'integer':
            out += b'\x03' + value
        elif kind == 'float':
            out += b'\x04' + value
        elif kind == 'long':
            out += b'\x05' + value
        elif kind == 'double':
            out += b'\x06' + value

    # Append everything after the constant pool
    out += data[pos:]
    return bytes(out), True


def patch_jar(input_path, output_path):
    """Patch all class files in a JAR."""
    patched_count = 0
    total_count = 0
    with zipfile.ZipFile(input_path, 'r') as zin:
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename.endswith('.class'):
                    total_count += 1
                    data, was_patched = patch_constant_pool(data)
                    if was_patched:
                        patched_count += 1
                zout.writestr(item, data)
    print(f"  Patched {patched_count}/{total_count} class files")
    return patched_count > 0


def main():
    os.makedirs(LIBS_DIR, exist_ok=True)

    for rel_path, output_name in JARS:
        url = f"{BASE_URL}/{rel_path}"
        local_jar = os.path.join(LIBS_DIR, rel_path.split("/")[-1])
        output_jar = os.path.join(LIBS_DIR, output_name)

        # Download if not cached
        if not os.path.exists(local_jar):
            print(f"Downloading {url}...")
            urllib.request.urlretrieve(url, local_jar)
            print(f"  Saved to {local_jar}")

        # Patch
        print(f"Patching {local_jar} -> {output_jar}")
        patch_jar(local_jar, output_jar)

    print("\nDone! Patched JARs are in libs/")


if __name__ == '__main__':
    main()
