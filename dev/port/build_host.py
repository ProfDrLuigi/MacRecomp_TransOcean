"""Link the verified Unity player and the native graphics host."""

import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import tempfile

from build import DEPS, MONO_BASE, PROFILE, REPO, verify

FRONTIER = REPO / "ports/farthest-frontier"


def link(build, jobs):
    deps = DEPS
    generated = build / "game.gen"
    output = build / "transocean-arm64"
    report = json.loads((generated / "report.json").read_text())
    images = {Path(image["path"]).name: image for image in report["images"]}
    if images.keys() != PROFILE["images"].keys() or int(images["mono.dll"]["base"], 0) != MONO_BASE:
        raise ValueError("Unexpected translation profile")
    for name, expected in PROFILE["images"].items():
        verify(Path(images[name]["path"]), expected)
    stronghold = runpy.run_path(str(REPO / "ports/stronghold-de/build_windows_host.py"))
    replace_once = stronghold["replace_once"]
    linker = shutil.which("ld64.lld")
    if not linker:
        raise ValueError("ld64.lld must be on PATH")
    env = os.environ | {"PCNATIVE_DEPS_ROOT": str(deps), "MACOSX_DEPLOYMENT_TARGET": "26.6"}

    def run(arguments, **kwargs):
        return subprocess.run(arguments, cwd=REPO, env=env, check=True, **kwargs)

    dry = run(["make", "-n", "PCNATIVE_STATIC_ONLY=0", "link", f"GEN={generated}", f"OUT={output}"],
              capture_output=True, text=True).stdout
    _, _, _, cc, ldflags, *objects = shlex.split(
        next(line for line in dry.splitlines() if line.startswith("./tools/link.sh ")))
    runtime = [obj for obj in objects if obj.startswith("build/rt/")]
    run(["make", f"-j{jobs}", *runtime])
    compiler = shlex.split(cc)

    def compile_object(source, target, *flags):
        run([*compiler, *flags, "-c", source, "-o", target])

    guest = [generated / Path(name).with_suffix(".o") for name in report["sources"]]
    guest.append(generated / "recomp_table.o")
    if any(not obj.is_file() for obj in guest):
        raise ValueError("Compile the generated ARM64 objects before linking the Mono host")
    with tempfile.TemporaryDirectory(prefix="transocean-host-", dir=output.parent) as temp:
        host = Path(temp)
        replacements = {}
        frontier = runpy.run_path(str(FRONTIER / "build_gc_host.py"))
        # Unity 4.6.1f1 x64 Mono uses Boehm's Win32 thread registry.
        profile = frontier["GcProfile"](
            checksums="", push_all=0x1571c2, push_all_stacks=0x155D58,
            suspend_return=0x155B53, context_returns=(0x155E21,),
            resume_returns=(0x155C24,), duplicate_return=0x1557b9,
        )
        threads = frontier["threads_source"](profile, image_base=MONO_BASE)
        threads = replace_once(threads, "pthread_attr_setstacksize(&at, 8u << 20)",
                               "pthread_attr_setstacksize(&at, 64u << 20)")
        notifications = """static __thread int mono_attached;
static void notify_mono_thread(int reason) {
    u64 mono = rt_module_handle("mono.dll");
    if (mono != 0x1f480000000ull || !rt_cur_ctx) return;
    mono_attached = reason == 2;
    const u64 args[3] = {mono, reason, 0};
    rt_guest_call(rt_cur_ctx, mono + 0x16aea8, 3, args);
}
"""
        threads = replace_once(threads, "static void finish_thread(Waitable *w, u32 code) {",
                               notifications + "\nstatic void finish_thread(Waitable *w, u32 code) {"
                               "\n    if (mono_attached && w == apc_thread) notify_mono_thread(3);")
        threads = replace_once(threads, "    rt_cur_ctx = c;\n    // Windows runs APCs",
                               "    rt_cur_ctx = c;\n    notify_mono_thread(2);\n    // Windows runs APCs")
        (host / "threads.c").write_text(threads)
        compile_object(host / "threads.c", host / "threads.o", "-DPCNATIVE_NATIVE_REFRESH=1")
        replacements["build/rt/threads.o"] = host / "threads.o"
        compile_object(REPO / "runtime/user32.c", host / "user32.o", "-DPCNATIVE_NATIVE_REFRESH=1")
        replacements["build/rt/user32.o"] = host / "user32.o"
        # The Mono runtime in Unity 4.6 emits rel32 calls between independently allocated code
        # pages. Keep these reservations within one 1 GiB window. The
        # pinned Boehm data allocator at 0x15aa00 also requests executable
        # memory. Its heap uses the regular VirtualAlloc path.
        kernel = (REPO / "runtime/kernel32.c").read_text()
        kernel = replace_once(kernel, "    void *p;\n    if (base) {", """    void *p;
    if (!base && (A4 & 0xf0) && LDS64(c->r[RSP]) != 0x1f48015aa00ull) {
        static pthread_mutex_t code_lock = PTHREAD_MUTEX_INITIALIZER;
        static u8 *next_page;
        static u64 remaining;
        const u64 span = 1ull << 30;
        pthread_mutex_lock(&code_lock);
        if (!next_page) {
            u8 *window = mmap(NULL, span + 0x10000, PROT_NONE, MAP_PRIVATE | MAP_ANON, -1, 0);
            if (window != MAP_FAILED) {
                next_page = (u8 *)(((u64)window + 0xffff) & ~0xffffull);
                remaining = span;
                if (window < next_page) munmap(window, next_page - window);
                munmap(next_page + span, window + span + 0x10000 - (next_page + span));
            }
        }
        p = NULL;
        if (size <= remaining && !mprotect(next_page, size, PROT_READ | PROT_WRITE)) {
            p = next_page;
            next_page += size;
            remaining -= size;
        }
        pthread_mutex_unlock(&code_lock);
        if (!p) { last_error = 8; RET(0); }
    } else if (base) {""")
        # Serve the shader programs in memory. All game file reads still use Steam.
        compile_object(Path(__file__).with_name("render.c"), host / "render.o",
                       "-O2", f"-I{build}")
        guest.append(host / "render.o")
        kernel = replace_once(kernel, "static int file_io(",
            "extern ssize_t transocean_read(int, void *, size_t, off_t);\nstatic int file_io(")
        kernel = replace_once(kernel, "pread((int)fd, rt_host_ptr(buf), n, off);",
                              "transocean_read((int)fd, rt_host_ptr(buf), n, off);")
        kernel = replace_once(kernel, " : read((int)fd, rt_host_ptr(buf), n);",
                              " : transocean_read((int)fd, rt_host_ptr(buf), n, -1);")
        (host / "kernel32.c").write_text(kernel)
        compile_object(host / "kernel32.c", host / "kernel32.o")
        replacements["build/rt/kernel32.o"] = host / "kernel32.o"
        # The player writes its log to the game directory even with -logFile.
        files = (REPO / "runtime/files.c").read_text()
        files = replace_once(files, "    if (anno1503_scene_path(rest, out, n)) {",
            """    // The Mac build clears the Unity cache root on every scene load.
    // Keep the save directory outside that tree even with the Windows player.
    static const char saves[] = "C:/users/wintomac/AppData/LocalLow/astragon Software GmbH/TransOcean/TransOcean";
    const size_t count = sizeof(saves) - 1;
    if (!strncasecmp(rest, saves, count) && (!rest[count] || rest[count] == '/')) {
        snprintf(out, n, "%s/users/wintomac/Documents/TransOcean%s", rt_user_data_dir(), rest + count);
        ci_resolve(out);
        return;
    }
    if (!strncasecmp(rest, "/wintomac/TransOcean_Data/SceneData/", 36)) {
        snprintf(out, n, "%s%s", rt_exe_dir(), rest + 9);
        ci_resolve(out);
        return;
    }
    if (!strcasecmp(rest, "C:/wintomac/TransOcean_Data/output_log.txt")) {
        snprintf(out, n, "%s/Unity.log", rt_user_data_dir());
        return;
    }
    if (anno1503_scene_path(rest, out, n)) {""")
        files = replace_once(files, "SHIM(GetFileSizeEx)",
            "extern off_t transocean_size(int, off_t);\nSHIM(GetFileSizeEx)")
        files = replace_once(files, "ST64(A2, (u64)st.st_size); RET(1); }",
            "ST64(A2, (u64)transocean_size(fd, st.st_size)); RET(1); }")
        files = replace_once(files, "if (A2) ST32(A2, (u32)((u64)st.st_size >> 32));",
            "st.st_size = transocean_size(fd, st.st_size); if (A2) ST32(A2, (u32)((u64)st.st_size >> 32));")
        (host / "files.c").write_text(files)
        compile_object(host / "files.c", host / "files.o")
        replacements["build/rt/files.o"] = host / "files.o"
        # Steamworks.NET queries the PE version resource of the Windows API
        # library. Its actual API calls use the signed macOS Steam client.
        steam = build / "GameData/steam_api64.dll"
        verify(steam, PROFILE["metadata"][steam.name])
        data = steam.read_bytes()
        offset = data.index("VS_VERSION_INFO".encode("utf-16le")) - 6
        length = int.from_bytes(data[offset:offset + 2], "little")
        if not 92 <= length <= len(data) - offset:
            raise ValueError("Invalid version resource")
        version = ", ".join(str(byte) for byte in data[offset:offset + length])
        resources = (REPO / "runtime/resources.c").read_text()
        resources = replace_once(resources, "    u64 module = rt_module_handle(path);",
            f"""    if (!strcasecmp(path, "C:\\\\wintomac\\\\steam_api64.dll") ||
        !strcasecmp(path, "steam_api64.dll")) {{
        static const u8 version[] = {{{version}}};
        *length = sizeof(version);
        return (u64)version;
    }}
    u64 module = rt_module_handle(path);""")
        (host / "resources.c").write_text(resources)
        compile_object(host / "resources.c", host / "resources.o")
        replacements["build/rt/resources.o"] = host / "resources.o"
        # The Unity player queries DXGI memory while using a separate D3D9
        # instance. Preserve the active instance across the temporary query.
        vulkan = (REPO / "runtime/vulkan.c").read_text()
        vulkan = replace_once(vulkan, "static VkDevice g_device;", """static VkDevice g_device;
static VkInstance instances[16];
static unsigned instance_count;
static pthread_mutex_t instance_lock = PTHREAD_MUTEX_INITIALIZER;""")
        vulkan = replace_once(vulkan, "    if (r == VK_SUCCESS) { g_instance = *(VkInstance *)A3; vk_generation++; }",
            """    if (r == VK_SUCCESS) {
        pthread_mutex_lock(&instance_lock);
        if (instance_count < 16) instances[instance_count++] = *(VkInstance *)A3;
        g_instance = *(VkInstance *)A3;
        vk_generation++;
        pthread_mutex_unlock(&instance_lock);
    }""")
        vulkan = replace_once(vulkan, "    if ((VkInstance)A1 == g_instance) { g_instance = NULL; g_device = NULL; vk_generation++; }",
            """    pthread_mutex_lock(&instance_lock);
    for (unsigned i = 0; i < instance_count; ++i) {
        if (instances[i] == (VkInstance)A1) {
            memmove(&instances[i], &instances[i + 1], (instance_count - i - 1) * sizeof(VkInstance));
            --instance_count;
            break;
        }
    }
    if ((VkInstance)A1 == g_instance) {
        g_instance = instance_count ? instances[instance_count - 1] : NULL;
        if (!g_instance) g_device = NULL;
        vk_generation++;
    }
    pthread_mutex_unlock(&instance_lock);""")
        (host / "vulkan.c").write_text(vulkan)
        compile_object(host / "vulkan.c", host / "vulkan.o")
        replacements["build/rt/vulkan.o"] = host / "vulkan.o"
        interpreter = stronghold["stronghold_interpreter"]()
        # Restore the saved Mono frame when a managed exception unwinds past
        # the caller of the generated x64 context restoration trampoline.
        interpreter = replace_once(interpreter,
            "caller == 0x1f480070794ull || caller == 0x1f480070771ull ||\n"
            "            caller == 0x1f48036eb96ull",
            "caller == 0x1f48013246eull || caller == 0x1f480132429ull")
        interpreter = replace_once(interpreter, "0x8b4910538b49084bull", "0x8b4918538b49104bull")
        interpreter = replace_once(interpreter, "    int jit = rt_jit_enabled(), boundary = 1;",
            """    int jit = rt_jit_enabled(), boundary = 1;
    if (rt_interp_is_exec(pc) && LD64(pc) == 0x8b49038b49d98b4cull &&
        LD64(pc + 8) == 0x8b4918538b49104bull) jit = 0;""")
        zydis = deps / "third_party/zydis"
        for unit, source in (("interp", interpreter), ("seh", stronghold["stronghold_unwind"]())):
            path = host / f"{unit}.c"
            path.write_text(source)
            target = path.with_suffix(".o")
            compile_object(path, target, "-O3", f"-I{zydis / 'include'}",
                           f"-I{zydis / 'zycore-include'}", "-DZYDIS_STATIC_BUILD", "-DZYCORE_STATIC_BUILD")
            replacements[f"build/rt/{unit}.o"] = target
        # Run ordinary managed calls inside the checked JIT code cache.
        jit = replace_once((REPO / "runtime/jit.c").read_text(),
                           "    jc->interpreter_control = interpreter_control;",
                           "    jc->interpreter_control = 0;")
        (host / "jit.c").write_text(jit)
        compile_object(host / "jit.c", host / "jit.o", "-O3", f"-I{zydis / 'include'}",
                       f"-I{zydis / 'zycore-include'}", "-DZYDIS_STATIC_BUILD", "-DZYCORE_STATIC_BUILD")
        replacements["build/rt/jit.o"] = host / "jit.o"
        marker = f"void f_{MONO_BASE + profile.push_all_stacks:x}(Ctx *c) {{"
        matches = [path for path in generated.glob("recomp_mono_*.c") if marker in path.read_text()]
        if len(matches) != 1:
            raise ValueError("Expected one generated Boehm stack scanner")
        original = matches[0]
        header, contents = original.read_text().split("\n", 1)
        patched = host / original.name
        patched.write_text(header + "\nextern void rt_frontier_gc_push_native_stacks(Ctx *);\n" +
                           replace_once(contents, marker, marker +
                               "\n    if (!c->resume_target) rt_frontier_gc_push_native_stacks(c);"))
        target = patched.with_suffix(".o")
        compile_object(patched, target, "-O1", "-fno-global-isel", "-mllvm",
                       "-aarch64-enable-copyelim=false", f"-I{generated}")
        guest[guest.index(original.with_suffix(".o"))] = target
        # MSVC's static longjmp restores the guest registers but also needs
        # to leave the intervening ARM64 frames. Pair it with the lifter's
        # --msvc-setjmp resume labels for this pinned Unity player.
        source = next(x for x in generated.glob("recomp_transocean_*.c") if "void f_100005bd010(Ctx *c) {" in x.read_text())
        header, contents = source.read_text().split("\n", 1)
        for address, call in (
            ("100005bd010", "rt_guest_setjmp(c, c->r[RCX]);"),
            ("100005bcf10", "rt_guest_longjmp(c, c->r[RCX], c->r[RDX]);"),
        ):
            marker = f"void f_{address}(Ctx *c) {{"
            contents = replace_once(contents, marker, marker + "\n    " + call)
        patched = host / source.name
        patched.write_text(header + "\nextern void rt_guest_setjmp(Ctx *, u64);"
                           "\nextern void rt_guest_longjmp(Ctx *, u64, u64);\n" + contents)
        target = patched.with_suffix(".o")
        compile_object(patched, target, "-O1", "-fno-global-isel", "-mllvm",
                       "-aarch64-enable-copyelim=false", f"-I{generated}")
        guest[guest.index(source.with_suffix(".o"))] = target
        # Match the exact single float4 upload at c2 in FX-Water4. The
        # alternative palettes only change RGB. Alpha and the wave, depth,
        # shore and reflection inputs stay under the original shader's control.
        shader = generated / "recomp_d3d9_0001.c"
        header, contents = shader.read_text().split("\n", 1)
        marker = "void f_3ed4000f9b0(Ctx *c) {"
        contents = replace_once(contents, marker, marker + """
    if (c->r[RDX] == 2 && c->r[R9] == 1 && c->r[R8]) {
        const u64 data = rt_host_addr(c->r[R8]);
        if (LD32(data + 12) == 0x3f70f0f1u) {
            static const float rotterdam[] = {0.055f, 0.225f, 0.265f, 0.94117647f};
            static const float temperate[] = {0.045f, 0.119f, 0.166f, 0.94117647f};
            if (LD32(data) == 0 && LD32(data + 4) == 0x3d70f0f1u &&
                LD32(data + 8) == 0x3ce0e0e1u)
                c->r[R8] = (u64)rotterdam;
            else if (LD32(data) == 0x3cacbbc6u && LD32(data + 4) == 0x3d5f4c6eu &&
                     LD32(data + 8) == 0x3dc3c3c0u)
                c->r[R8] = (u64)temperate;
        }
    }
""")
        patched = host / shader.name
        patched.write_text(header + "\n" + contents)
        target = patched.with_suffix(".o")
        compile_object(patched, target, "-O2", "-fno-global-isel", "-mllvm",
                       "-aarch64-enable-copyelim=false", f"-I{generated}")
        guest[guest.index(shader.with_suffix(".o"))] = target
        # Keep machine-specific source paths out of the signed ARM64 executable.
        # The launcher resolves every module from its own validated runtime directory.
        table = (generated / "recomp_table.c").read_text()
        for image in report["images"]:
            path = Path(image["path"])
            table = replace_once(table, json.dumps(str(path)), json.dumps(path.name))
        local_table = host / "recomp_table.c"
        local_table.write_text(table)
        table_object = local_table.with_suffix(".o")
        compile_object(local_table, table_object, f"-I{generated}")
        guest[guest.index(generated / "recomp_table.o")] = table_object
        pending = host / output.name
        run([*compiler, f"--ld-path={linker}", *shlex.split(ldflags), "-o", pending,
             *guest, *[replacements.get(obj, obj) for obj in objects]])
        stronghold["extend_mach_stack"](pending)
        run(["/usr/bin/strip", "-S", "-x", pending])
        frameworks = output.parent / "Frameworks"
        tools = runpy.run_path(str(REPO / "tools/package_app.py"))
        libraries = tools["bundle_dylibs"](
            str(pending), str(frameworks), [],
            search_paths=(str(deps / "native-deps/install/lib"),
                          str(deps / "wintomac/third_party/vkd3d/install/lib"),
                          str(deps / "wintomac/third_party/spirv-cross/install/lib")),
        )
        run(["/usr/bin/install_name_tool", "-delete_rpath", "@executable_path/../Frameworks",
             "-add_rpath", "@executable_path/Frameworks", pending])
        for name in libraries:
            library = frameworks / name
            run(["/usr/bin/codesign", "--force", "--sign", "-", library])
            run(["/usr/bin/codesign", "--verify", "--strict", library])
        run(["/usr/bin/codesign", "--force", "--sign", "-", pending])
        run(["/usr/bin/codesign", "--verify", "--strict", pending])
        pending.replace(output)
