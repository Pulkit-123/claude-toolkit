"""Convert an Office file to PDF with LibreOffice. The conversion works on a copy, so the original is never opened in place."""
import os
import shutil
from pathlib import Path

from rc_core import CheckError, run

CONVERT_TIMEOUT = 240


def office_to_pdf(src, workdir):
    name = os.path.basename(src)
    copy_dir = os.path.join(workdir, "src")
    out_dir = os.path.join(workdir, "pdf")
    os.makedirs(copy_dir)
    os.makedirs(out_dir)
    copy = os.path.join(copy_dir, name)
    shutil.copyfile(src, copy)
    profile = Path(workdir, "profile").as_uri()  # private profile: no shared LibreOffice state
    args = ["soffice", "--headless", "--norestore", f"-env:UserInstallation={profile}",
            "--convert-to", "pdf", "--outdir", out_dir, copy]
    proc = run(args, CONVERT_TIMEOUT)
    pdf = os.path.join(out_dir, os.path.splitext(name)[0] + ".pdf")
    if proc.returncode != 0 or not os.path.exists(pdf):
        raise CheckError("LibreOffice could not convert this file; it may be corrupt or password-protected. "
                         "Save a PDF copy and check that instead.")
    return pdf
