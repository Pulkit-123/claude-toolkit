# Opens a .docx in Microsoft Word via COM, updates all fields and Tables of Contents,
# saves the .docx with populated field caches, and exports a PDF.
# Note: written for Windows Word COM; cannot be tested on macOS.
param(
    [Parameter(Mandatory = $true)][string]$DocxPath,
    [Parameter(Mandatory = $true)][string]$PdfPath
)

$ErrorActionPreference = "Stop"
$word = $null
$doc = $null

try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0  # wdAlertsNone

    $doc = $word.Documents.Open((Resolve-Path $DocxPath).Path)
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) {
        $toc.Update()
    }
    $doc.Save()
    $doc.ExportAsFixedFormat($PdfPath, 17)  # wdExportFormatPDF = 17
}
finally {
    if ($doc -ne $null) {
        $doc.Close($false)
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc) | Out-Null
    }
    if ($word -ne $null) {
        $word.Quit($false)
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
}
