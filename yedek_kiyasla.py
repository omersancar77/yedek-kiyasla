"""İki klasördeki normal dosyaları salt okunur biçimde karşılaştırın."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import stat
import sys


REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
HEADERS = (
    ("left_only", "Yalnızca 1. klasörde"),
    ("right_only", "Yalnızca 2. klasörde"),
    ("changed", "İçeriği farklı"),
    ("problems", "Atlanan veya doğrulanamayan"),
)


def redirect(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & REPARSE
    )


def safe_root(path):
    root = Path(os.path.abspath(path))
    for current in (*reversed(root.parents), root):
        info = current.lstat()
        if redirect(info):
            raise ValueError(f"Bağlantı veya yeniden yönlendirme: {current}")
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"Klasör değil: {current}")
    return root


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def digest_file(path, previous):
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    contents = hashlib.sha256()
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or signature(info) != signature(previous):
            raise OSError("Dosya tarama sırasında değişti.")
        while chunk := stream.read(1024 * 1024):
            contents.update(chunk)
        after = path.lstat()
        if redirect(after) or signature(after) != signature(info):
            raise OSError("Dosya okuma sırasında değişti.")
        if signature(os.fstat(stream.fileno())) != signature(info):
            raise OSError("Dosya okuma sırasında değişti.")
    return contents.hexdigest()


@dataclass
class Inventory:
    files: dict = field(default_factory=dict)
    blocked: dict = field(default_factory=dict)


def inventory(path):
    result = Inventory()
    try:
        root = safe_root(path)
    except (OSError, ValueError) as exc:
        result.blocked[()] = str(exc)
        return result
    pending = [(root, ())]
    while pending:
        directory, prefix = pending.pop()
        try:
            info = directory.lstat()
            if redirect(info) or not stat.S_ISDIR(info.st_mode):
                raise OSError("Klasör değişti veya bir bağlantıya dönüştü.")
            with os.scandir(directory) as children:
                for child in children:
                    key = (*prefix, child.name)
                    try:
                        info = child.stat(follow_symlinks=False)
                        if redirect(info):
                            result.blocked[key] = "Bağlantı veya yeniden yönlendirme."
                        elif stat.S_ISDIR(info.st_mode):
                            pending.append((Path(child.path), key))
                        elif stat.S_ISREG(info.st_mode):
                            result.files[key] = digest_file(Path(child.path), info)
                        else:
                            result.blocked[key] = "Normal dosya veya klasör değil."
                    except OSError as exc:
                        result.blocked[key] = str(exc)
        except OSError as exc:
            result.blocked[prefix] = str(exc)
    return result


def obscured(path, blocked):
    return any(path[:length] in blocked for length in range(len(path) + 1))


@dataclass
class Report:
    left_only: list = field(default_factory=list)
    right_only: list = field(default_factory=list)
    changed: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    same: int = 0

    @property
    def exit_code(self):
        if self.problems:
            return 2
        return int(bool(self.left_only or self.right_only or self.changed))

    def render(self):
        lines = [
            ("Dosyalar aynı." if self.exit_code == 0 else
             "Tarama eksik: tam eşleşme doğrulanamadı." if self.exit_code == 2 else
             "Fark bulundu."),
            f"İçeriği aynı doğrulanan dosya: {self.same}",
        ]
        for key, label in HEADERS:
            items = getattr(self, key)
            lines.extend((f"\n{label}: {len(items)}", *(f"  {item}" for item in items)))
        return "\n".join(lines)


def compare(first, second):
    sides = [inventory(first), inventory(second)]
    left, right = sides
    report = Report()
    for number, side in enumerate(sides, 1):
        for key, reason in sorted(side.blocked.items()):
            report.problems.append(f"{number}. klasör | {'/'.join(key) or '.'} | {reason}")
    for key in sorted(left.files.keys() | right.files.keys()):
        if any(obscured(key, side.blocked) for side in sides):
            continue
        name = "/".join(key)
        if key not in right.files:
            report.left_only.append(name)
        elif key not in left.files:
            report.right_only.append(name)
        elif left.files[key] != right.files[key]:
            report.changed.append(name)
        else:
            report.same += 1
    return report


def gui():
    try:
        import tkinter as tk
        from tkinter import filedialog, ttk
        from tkinter.scrolledtext import ScrolledText
        window = tk.Tk()
    except Exception as exc:
        print(f"Pencere açılamadı: {exc}\nKomut satırı için --help kullanın.", file=sys.stderr)
        return 2

    import queue
    import threading

    window.title("Yedek Kıyasla")
    window.minsize(560, 400)
    container = ttk.Frame(window, padding=16)
    container.pack(fill="both", expand=True)
    container.columnconfigure(1, weight=1)
    container.rowconfigure(4, weight=1)
    paths = [tk.StringVar(), tk.StringVar()]
    status = tk.StringVar(value="Karşılaştırılacak iki klasör seçin.")
    messages = queue.Queue()
    controls = []

    def select(var):
        value = filedialog.askdirectory(parent=window, mustexist=True)
        if value:
            var.set(value)

    for row, var in enumerate(paths):
        ttk.Label(container, text=f"{row + 1}. klasör").grid(row=row, column=0, sticky="w")
        ttk.Entry(container, textvariable=var, state="readonly").grid(
            row=row, column=1, padx=8, pady=5, sticky="ew"
        )
        button = ttk.Button(container, text="Seç…", command=lambda v=var: select(v))
        button.grid(row=row, column=2)
        controls.append(button)
    output = ScrolledText(container, wrap="word", height=14, state="disabled")
    output.grid(row=4, column=0, columnspan=3, sticky="nsew")

    def run(first, second):
        try:
            report = compare(first, second)
            messages.put((report.render(), "Tarama tamamlandı." if report.exit_code != 2
                          else "Tarama eksik: aşağıdaki ayrıntılara bakın."))
        except Exception as exc:
            messages.put((str(exc), "Tarama başarısız."))

    def start():
        values = tuple(var.get() for var in paths)
        if not all(values):
            status.set("Önce iki klasörü de seçin.")
            return
        for widget in controls:
            widget.configure(state="disabled")
        status.set("Dosyaların içeriği okunuyor…")
        threading.Thread(target=run, args=values, daemon=True).start()

    def poll():
        try:
            result, summary = messages.get_nowait()
        except queue.Empty:
            pass
        else:
            status.set(summary)
            output.configure(state="normal")
            output.delete("1.0", "end")
            output.insert("1.0", result)
            output.configure(state="disabled")
            for widget in controls:
                widget.configure(state="normal")
        window.after(100, poll)

    button = ttk.Button(container, text="Karşılaştır", command=start)
    button.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 3))
    controls.append(button)
    ttk.Label(container, textvariable=status).grid(row=3, columnspan=3, sticky="w", pady=6)
    window.after(100, poll)
    window.mainloop()
    return 0


def main(argv=None):
    values = sys.argv[1:] if argv is None else argv
    if not values:
        return gui()
    parser = argparse.ArgumentParser(
        description="İki klasörü SHA-256 ile karşılaştırır. Dosyalara yazmaz."
    )
    parser.add_argument("ilk", help="1. klasör yolu")
    parser.add_argument("ikinci", help="2. klasör yolu")
    args = parser.parse_args(values)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    report = compare(args.ilk, args.ikinci)
    print(report.render())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
