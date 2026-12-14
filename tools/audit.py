"""Build portable host objects with the NDK and inventory Android blockers."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
from build import CC, FW, OUT, LOCAL, ROOT, BIN

# Applied only to temporary sources. Bionic sockaddr doesn't have BSD len fields.
CHANGES = {
    "sockets.c": [
        ("a->sin_len = sizeof *a; ", ""), ("a->sin6_len = sizeof *a; ", ""),
        ("int one = 1; setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);", ""),
        ("(size_t)(int32_t)A2, (int)A3 & 1", "(size_t)(int32_t)A2, MSG_NOSIGNAL | ((int)A3 & 1)"),
        ("<net/if_dl.h>", "<netpacket/packet.h>"), ("AF_LINK", "AF_PACKET"),
        ("sockaddr_dl", "sockaddr_ll"), ("sdl_alen", "sll_halen"), ("LLADDR(dl)", "dl->sll_addr"),
        ("if (i->ifa_data) mtu = (int)((struct if_data *)i->ifa_data)->ifi_mtu;", """
                int query_fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
                if (query_fd >= 0) {
                    struct ifreq req = {0};
                    strlcpy(req.ifr_name, i->ifa_name, sizeof req.ifr_name);
                    if (ioctl(query_fd, SIOCGIFMTU, &req) == 0) mtu = req.ifr_mtu;
                    close(query_fd);
                }"""),
    ],
    "ucrt.c": [("<malloc/malloc.h>", "<malloc.h>"), ("malloc_size(", "malloc_usable_size("),
               ("mergesort(PTR(A0), A1, A2, guest_cmp) == 0 || (qsort(PTR(A0), A1, A2, guest_cmp), 0);",
                "qsort(PTR(A0), A1, A2, guest_cmp);")],
    "ucrt_stdio.c": [("st_atimespec", "st_atim"), ("st_mtimespec", "st_mtim"),
                     ("st_ctimespec", "st_ctim"), ("st.st_birthtimespec.tv_sec", "-1")],
    # Leave Vulkan worker threads on the normal system scheduling policy.
    "vkwarm.c": [("#include <pthread/qos.h>", ""),
                 ("pthread_set_qos_class_self_np(warm_only ? QOS_CLASS_USER_INITIATED : QOS_CLASS_UTILITY, 0);", "")],
}
HOST = OUT / "host"


def check(path):
    src = path
    if path.name in CHANGES:
        body = path.read_text(encoding="utf8")
        for old, new in CHANGES[path.name]:
            if old not in body:
                raise RuntimeError(f"Version mismatch in {path.name}: {old}")
            body = body.replace(old, new)
        src = HOST / path.name
        src.write_text(body, encoding="utf8")
    obj = HOST / (path.name + ".o")
    task = subprocess.run([*CC, "-I", FW / "third_party/vulkan/include", "-include", ROOT / "android/uptime.h",
                           "-c", src, "-o", obj], capture_output=True, encoding="utf8", errors="replace")
    (HOST / (path.name + ".log")).write_text(task.stderr, encoding="utf8")
    if not task.returncode:
        return path.name, "ok"
    reason = next((s.split("error: ", 1)[1] for s in task.stderr.splitlines()
                   if "error: " in s), task.stderr.strip())
    return path.name, reason


if __name__ == "__main__":
    files = sorted((FW / "runtime").glob("*.[cm]")) + sorted((LOCAL / "WotW-Recomp").glob("*.c"))
    HOST.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(check, files))
    objects = [HOST / (name + ".o") for name, reason in rows if reason == "ok"]
    library = OUT / "libhost-partial.a"
    library.unlink(missing_ok=True)
    subprocess.run([BIN / "llvm-ar.exe", "rcs", library, *objects], check=True)
    lines = [f"{name}\t{reason}" for name, reason in rows]
    print(f"{len(objects)} / {len(rows)} compiled; see build/runtime.tsv")
    (OUT / "runtime.tsv").write_text("source\tfirst_error\n" + "\n".join(lines) + "\n", encoding="utf8")
