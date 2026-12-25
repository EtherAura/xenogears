#!/usr/bin/env python3
"""The decomp's source release: the tagged tree as a tarball, its sum and a tools SBOM.

    python3 -I .github/scripts/release-source.py version TAG
    python3 -I .github/scripts/release-source.py build TAG OUTDIR

TAG is a release tag, vYYYY.MM.N, then vYYYY.MM.DD.R: release_version.py, beside
this file, has the rules.

`build` archives the commit the tag names (never the working tree), so a file
that is not in the tagged tree cannot get in. It refuses, before writing
anything, an archive that holds something built or extracted: a directory
named build, bin or disc, an executable, object or disc-image name, a file
that is not UTF-8 text (every file in this tree is text; a PlayStation
executable, an object or disc data is not), or a link. A matching build
reproduces the original game's code byte for byte, so it is never released:
each player builds it from their own disc.

OUTDIR gets exactly three files:
    xenogears-<version>.tar.gz             the tagged tree, under xenogears-<version>/
    xenogears-<version>.tar.gz.sha256      its SHA-256, in sha256sum's format
    xenogears-<version>-tools.cdx.json     CycloneDX SBOM of the tools
The tarball is reproducible: git archive takes every time stamp from the
commit, and the gzip header carries none. The SBOM lists every file under
tools/ with its SHA-256, the Python packages pinned in requirements.txt with
the SHA-256 of each file pip may install for them, and the toolchain, pip and
m2c pinned in tools/setup.sh, all read from the tagged tree. A pin it cannot
read stops the build.
"""

import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import uuid
from pathlib import PurePosixPath

sys.dont_write_bytecode = True  # no __pycache__ in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I adds no folder
from release_version import TAG_RULE, version_of_tag  # noqa: E402

FORBIDDEN_DIRS = {"build", "bin", "disc"}
FORBIDDEN_SUFFIXES = {
    ".exe", ".elf", ".o", ".obj", ".a", ".lib", ".so", ".dll", ".dylib", ".cpe", ".psx", ".psexe",
    ".bin", ".iso", ".img", ".cue", ".ccd", ".sub", ".mdf", ".mds", ".nrg", ".pbp", ".chd", ".ecm",
    ".toc", ".xa", ".str", ".zip", ".7z", ".rar", ".gz", ".xz", ".bz2", ".zst", ".tar",
}
# The disc's boot executables: SLUS_006.64, SLPS_011.60 and their kind.
EXECUTABLE_NAME = re.compile(r"s[cl][a-z][a-z]_\d{3}\.\d{2}(;1)?|system\.cnf(;1)?", re.I)
CD_SYNC = b"\x00" + b"\xff" * 10 + b"\x00"


class Refused(Exception):
    pass


def version(tag):
    ver = version_of_tag(tag)
    if ver is None:
        raise Refused(f"release tag {tag!r} is not {TAG_RULE}")
    return ver


def git(*args):
    result = subprocess.run(["git", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise Refused(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def tagged_commit(tag):
    commit = git("rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}").decode().strip()
    head = git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    if commit != head:
        raise Refused(f"the checkout is {head}, not the commit {tag} names ({commit})")
    return commit


def payload_problem(name, data):
    """Why this file may not be released, or None."""
    path = PurePosixPath(name)
    lowered = [part.lower() for part in path.parts]
    for part in lowered[:-1]:
        if part in FORBIDDEN_DIRS:
            return f"inside a {part}/ directory"
    if path.suffix.lower() in FORBIDDEN_SUFFIXES:
        return f"a {path.suffix} file"
    if EXECUTABLE_NAME.fullmatch(path.name):
        return "named like a disc's boot file"
    if data.startswith(b"PS-X EXE"):
        return "a PlayStation executable"
    if data.startswith(b"\x7fELF"):
        return "an ELF object or executable"
    if data.startswith(b"!<arch>\n"):
        return "an object archive"
    if data.startswith(CD_SYNC):
        return "raw CD sectors"
    if any(data[offset:offset + 5] == b"CD001" for offset in (0x8001, 0x9319)):
        return "an ISO 9660 disc image"
    if b"\x00" in data:
        return "binary data"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "not UTF-8 text"
    return None


def checked_members(tar_bytes, prefix):
    """{path in the tree: bytes} of a git archive, or Refused for anything that may not ship."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tar:
        for member in tar.getmembers():
            name = member.name
            if member.isdir() and name == prefix.rstrip("/"):
                continue
            if not name.startswith(prefix) or ".." in PurePosixPath(name).parts or name.startswith("/"):
                raise Refused(f"{name}: outside {prefix}")
            rel = name[len(prefix):].rstrip("/")
            if member.isdir():
                if rel and rel.split("/")[-1].lower() in FORBIDDEN_DIRS:
                    raise Refused(f"{rel}/: a {rel.split('/')[-1]}/ directory")
                continue
            if not member.isreg():
                raise Refused(f"{rel}: a link or special file")
            data = tar.extractfile(member).read()
            problem = payload_problem(rel, data)
            if problem:
                raise Refused(f"{rel}: {problem}")
            files[rel] = data
    if not files:
        raise Refused("the tagged tree is empty")
    return files


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def hashes(sums):
    return [{"alg": "SHA-256", "content": digest} for digest in sums]


def pypi_component(name, ver, sums):
    """A package pinned to a version on PyPI, with the SHA-256 of each of its files that may be installed."""
    purl_name = re.sub(r"[-_.]+", "-", name).lower()
    return {"type": "library", "name": name, "version": ver, "purl": f"pkg:pypi/{purl_name}@{ver}",
            "hashes": hashes(sums)}


def github_component(name, url, commit):
    """A GitHub repository (its https URL, with or without .git) pinned to a commit."""
    owner, repo = url.removeprefix("https://github.com/").removesuffix(".git").split("/")
    return {"type": "library", "name": name, "version": commit, "purl": f"pkg:github/{owner}/{repo}@{commit}",
            "externalReferences": [{"type": "vcs", "url": url}]}


def assignments(text):
    return dict(re.findall(r"^([A-Z][A-Z0-9_]*)=([A-Za-z0-9._-]+)[ \t]*$", text, re.M))


def toolchain(setup):
    """The downloads, pip and the repositories tools/setup.sh pins, as CycloneDX components."""
    values = assignments(setup)
    components = []
    used = {"BINUTILS_SHA256", "OBJDIFF_SHA256", "PIP_SHA256"}  # each is read below, or the build stops there

    def fetched(name, ver, digest, url):
        components.append({
            "type": "application", "name": name, "version": ver, "hashes": hashes([digest]),
            "externalReferences": [{"type": "distribution", "url": url}],
        })

    def cloned(name, url, var):
        commit = values.get(var)
        if not commit or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise Refused(f"tools/setup.sh: {var} is not a commit")
        used.add(var)
        components.append(github_component(name, url, commit))

    for prefix, name in (("BINUTILS", "binutils"), ("OBJDIFF", "objdiff-cli")):
        ver, digest = values.get(f"{prefix}_VER"), values.get(f"{prefix}_SHA256")
        if not ver or not digest:
            raise Refused(f"tools/setup.sh: no {prefix}_VER and {prefix}_SHA256")
        urls = re.findall(r'"(https://[^"\s]*\$' + prefix + r'_VER[^"\s]*)"', setup)
        if len(urls) != 1:
            raise Refused(f"tools/setup.sh: not one download URL for {name}")
        fetched(name, ver, digest, urls[0].replace(f"${prefix}_VER", ver))
    gcc = re.search(r"^OLD_GCC=\(\n(.*?)^\)", setup, re.M | re.S)
    url = re.findall(r'"(https://[^"\s]*\$release/\$name[^"\s]*)"', setup)
    if not gcc or len(url) != 1:
        raise Refused("tools/setup.sh: no OLD_GCC list and its download URL")
    for line in gcc.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        entry = re.fullmatch(r'"(\S+)\s+(\S+)\s+([0-9a-f]{64})"', line)
        if not entry:
            raise Refused(f"tools/setup.sh: an OLD_GCC entry is not 'name release sha256': {line}")
        name, release, digest = entry.groups()
        fetched(name, release, digest, url[0].replace("$release", release).replace("$name", name))
    for clone, folder, var in re.findall(
            r'git clone --quiet (https://github\.com/\S+?\.git) "\$TC/([\w-]+)"\s*\n'
            r'\s*git -C "\$TC/\2" checkout --quiet "\$(\w+)"', setup):
        cloned(folder, clone, var)

    # The .venv's own pip, a bash array of its files' sums, and what pip installs from a repository.
    pip_ver, pip_sums = values.get("PIP_VER"), re.search(r"^PIP_SHA256=\(([^)]*)\)[ \t]*$", setup, re.M)
    sums = pip_sums.group(1).split() if pip_sums else []
    if not pip_ver or not sums or not all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in sums):
        raise Refused("tools/setup.sh: no PIP_VER and PIP_SHA256=(sha256 ...)")
    components.append(pypi_component("pip", pip_ver, sums))
    for name, url, var in re.findall(
            r'"([\w.-]+) @ git\+(https://github\.com/[\w.-]+/[\w.-]+)@\$(\w+)"', setup):
        cloned(name, url, var)

    # A pin that none of the above read would be missing from the list: stop instead.
    for var in re.findall(r"^[ \t]*(\w+_(?:COMMIT|SHA256))=", setup, re.M):
        if var not in used:
            raise Refused(f"tools/setup.sh: {var} pins something this list does not name")
    return components


def requirement_lines(text):
    """The lines of a requirements file as pip reads them: a backslash at a line's end joins the next line to it,
    and # starts a comment at a line's start or after white space."""
    joined = ""
    for raw in text.splitlines():
        comment = raw.lstrip().startswith("#")
        if raw.endswith("\\") and not comment:
            joined += raw[:-1]
            continue
        line = re.sub(r"(^|\s)#.*", "", joined if comment else joined + raw).strip()
        joined = ""
        if line:
            yield line
    if joined:
        raise Refused(f"requirements.txt: nothing follows the last backslash: {joined.strip()}")


def python_packages(requirements):
    components = []
    for line in requirement_lines(requirements):
        pinned = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[\w,]+\])?==([\w.+!-]+)"
                              r"((?:\s+--hash=sha256:[0-9a-f]{64})+)", line)
        git_pin = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*) @ git\+(https://github\.com/[\w.-]+/[\w.-]+)"
                               r"@([0-9a-f]{40})", line)
        if pinned:
            name, ver, options = pinned.groups()
            components.append(pypi_component(name, ver, re.findall(r"sha256:(\w+)", options)))
        elif git_pin:
            components.append(github_component(*git_pin.groups()))
        else:
            raise Refused(f"requirements.txt: not an exact pin with its sha256 sums: {line}")
    return components


def sbom(ver, commit, files, tarball_digest):
    for needed in ("requirements.txt", "tools/setup.sh"):
        if needed not in files:
            raise Refused(f"the tagged tree has no {needed}")
    components = [{"type": "file", "name": path, "hashes": hashes([sha256(data)])}
                  for path, data in sorted(files.items()) if path.startswith("tools/")]
    components += python_packages(files["requirements.txt"].decode())
    components += toolchain(files["tools/setup.sh"].decode())
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'sha256:' + tarball_digest)}",
        "version": 1,
        "metadata": {
            "tools": {"components": [{"type": "application", "name": "release-source.py"}]},
            "component": {
                "type": "application", "name": "xenogears", "version": ver,
                "description": "Matching decompilation of Xenogears (PlayStation): source and tools",
                "hashes": hashes([tarball_digest]),
                "properties": [{"name": "git:commit", "value": commit}],
            },
        },
        "components": components,
    }


def build(tag, outdir):
    ver = version(tag)
    commit = tagged_commit(tag)
    prefix = f"xenogears-{ver}/"
    tar_bytes = git("archive", "--format=tar", f"--prefix={prefix}", commit)
    files = checked_members(tar_bytes, prefix)
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0) as gz:
        gz.write(tar_bytes)
    tarball = buffer.getvalue()
    digest = sha256(tarball)
    name = f"xenogears-{ver}.tar.gz"
    outputs = {
        name: tarball,
        f"{name}.sha256": f"{digest}  {name}\n".encode(),
        f"xenogears-{ver}-tools.cdx.json":
            (json.dumps(sbom(ver, commit, files, digest), indent=2) + "\n").encode(),
    }
    # Everything is checked and made before the first file is written.
    if os.path.exists(outdir) and os.listdir(outdir):
        raise Refused(f"{outdir} is not empty")
    os.makedirs(outdir, exist_ok=True)
    for out, data in outputs.items():
        with open(os.path.join(outdir, out), "xb") as handle:
            handle.write(data)
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"version={ver}\ntarball={name}\nsha256={digest}\n")
    print(f"{digest}  {name} ({len(files)} files from {commit})")


def main(argv):
    try:
        if len(argv) == 2 and argv[0] == "version":
            print(version(argv[1]))
        elif len(argv) == 3 and argv[0] == "build":
            build(argv[1], argv[2])
        else:
            sys.exit(__doc__.split("\n\n")[1])
    except Refused as error:
        print(f"release-source: refused: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
