-- Opens a .docx in Microsoft Word, refreshes all fields (TOC/PAGE/SEQ/REF), exports a
-- PDF from Word's own render, and closes without re-saving the .docx (the caller already
-- has the .docx it wants; this only needs Word's rendering + field computation).
--
-- Best-effort by design: the caller (qa/render.py) wraps this whole script in a hard
-- timeout, since command-line app activation can hang on some macOS versions.
on run argv
    set docxPath to item 1 of argv
    set pdfPath to item 2 of argv

    tell application "Microsoft Word"
        set theDoc to open (POSIX file docxPath)
        try
            do script "ActiveDocument.Fields.Update" & return
        end try
        save as theDoc file name pdfPath file format format PDF
        close theDoc saving no
    end tell
end run
