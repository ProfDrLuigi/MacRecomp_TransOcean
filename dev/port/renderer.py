"""Assemble the D3D9 rendering programs for the matching Steam Mac shaders."""
from pathlib import Path
import struct
import re
import hashlib
import mmap
import argparse
import json

FILES = ('Resources/unity_builtin_extra', 'resources.assets', 'sharedassets0.assets',
         'sharedassets1.assets', 'sharedassets7.assets', 'sharedassets31.assets')
PROGRAM = re.compile(rb'SubProgram "opengl " \{[\s\S]*?"\n\}')
DX = re.compile(rb'SubProgram "d3d9 " \{[\s\S]*?"\n\}')
STAGE = re.compile(rb'Program "(?:vp|fp)" \{')

def shaders(data):
    start = struct.unpack_from('>I', data, 12)[0]
    count = struct.unpack_from('<I', data, 40)[0]
    for i in range(count):
        row = 44 + i*20
        offset, size, kind = struct.unpack_from('<IIi', data, row+4)
        if kind != 48:
            continue
        pos = start+offset
        name_size = struct.unpack_from('<I', data, pos)[0]
        text = pos+4+(name_size+3 & ~3)
        length = struct.unpack_from('<I', data, text)[0]
        script = data[text+4:text+4+length]
        name = script.split(b'"')[1].decode()
        yield name, row, pos, size, text, script

def ui_programs(font):
    # The 4.6 UI shaders need the tint and alpha test on D3D9.
    uv = b'MAD oT0.xy, v2, c4, c4.zwzw' if font else b'mov oT0.xy, v2'
    st = b'Vector 4 [_MainTex_ST]\n' if font else b''
    color = b'5' if font else b'4'
    vp = b'''SubProgram "d3d9 " {
Bind "vertex" Vertex
Bind "color" Color
Bind "texcoord" TexCoord0
Matrix 0 [glstate_matrix_mvp]
''' + st + b'Vector ' + color + b''' [_Color]
"vs_2_0
dcl_position0 v0
dcl_color0 v1
dcl_texcoord0 v2
m4x4 oPos, v0, c0
mul oD0, v1, c''' + color + b'\n' + uv.lower() + b'\n"\n}'
    tint = b'mov r0.xyz, v0\nmul r0.w, r0.w, v0.w' if font else b'mul r0, r0, v0'
    fp = b'''SubProgram "d3d9 " {
SetTexture 0 [_MainTex] 2D 0
"ps_2_0
def c0, 0.01, 0.0, 0.0, 0.0
dcl t0.xy
dcl v0
dcl_2d s0
texld r0, t0, s0
''' + tint + b'''
add r1, r0.w, -c0.x
texkill r1
mov oC0, r0
"
}'''
    return [vp, fp]

def stages(script):
    points = [m.start() for m in STAGE.finditer(script)] + [len(script)]
    return [script[a:b] for a,b in zip(points,points[1:])]

def program_set(src, dst, name):
    if name in ('UI/Default','UI/Default Font'):
        return ui_programs(name.endswith(' Font'))
    gl = stages(src)
    dx = stages(dst)
    if len(gl) != len(dx):
        raise ValueError(name)
    result=[]
    for op, win in zip(gl,dx):
        gl_keys = [sorted(re.findall(rb'"[^"]+"', s)) for s in re.findall(rb'Keywords \{[^\n]+',op)]
        dx_keys = [sorted(re.findall(rb'"[^"]+"', s)) for s in re.findall(rb'Keywords \{[^\n]+',b'\n'.join(DX.findall(win)))]
        if sorted(gl_keys) != sorted(dx_keys):
            raise ValueError('Keywords ' + name)
        block = b'\n'.join(DX.findall(win))
        if not block:
            raise ValueError('D3D9 ' + name)
        result.append(block)
    return result

def program_sources(src, dst, name):
    parts = stages(src)
    programs = program_set(src, dst, name)
    if len(parts) != len(programs):
        raise ValueError(name)
    cursor = 0
    for part, program in zip(parts, programs):
        matches = list(PROGRAM.finditer(part))
        if not matches:
            raise ValueError(name)
        start = src.index(part, cursor)
        cursor = start + len(part)
        yield start + matches[0].start(), start + matches[-1].end(), program


def generate(steam, windows, output, manifest):
    # The generated header contains renderer programs and offsets only.
    # Shader properties, passes, object metadata and all other data are read
    # from the installed game at runtime.
    files = []
    count = 0
    with output.open("w") as out:
        for index, file in enumerate(FILES):
            for path, hashes in ((steam/file, manifest["steam"]), (windows/file, manifest["renderer"])):
                relative = str(path.relative_to(steam if path == steam/file else windows))
                with path.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != hashes[relative]:
                        raise ValueError(f"Unmatched shader input {file}")
            with (windows/file).open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                windows_scripts = {x[0]: x[-1] for x in shaders(data)}
            records = []
            with (steam/file).open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                header_size = struct.unpack_from(">I", data, 12)[0]
                for name, row, pos, size, text, script in shaders(data):
                    if not PROGRAM.search(script):
                        continue
                    identifier = f"programs_{count}"
                    out.write(f"static const Program {identifier}[] = {{\n")
                    for start, end, program in program_sources(script, windows_scripts.get(name), name):
                        # Fixed-length string literals avoid a generated C file per program.
                        out.write(f"    {{{start}, {end}, {len(program)},\n")
                        for line in program.splitlines(keepends=True):
                            out.write("        " + json.dumps(line.decode("ascii")) + "\n")
                        out.write("    },\n")
                    out.write("};\n")
                    records.append(f"    {{{row}, {pos}, {size}, {text}, {len(script)}, ARRAY_COUNT({identifier}), {identifier}}},\n")
                    count += 1
                out.write(f"static const Shader shaders_{index}[] = {{\n")
                out.writelines(records)
                out.write("};\n")
                files.append(f'    {{"{file}", {len(data)}, {header_size}, ARRAY_COUNT(shaders_{index}), shaders_{index}}},\n')
        out.write("static const File files[] = {\n")
        out.writelines(files)
        out.write("};\n")
    if count != 63:
        raise ValueError("Incomplete renderer")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("steam_data", type=Path)
    parser.add_argument("windows_data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("inputs.json").read_text())
    generate(args.steam_data, args.windows_data, args.output, manifest)
