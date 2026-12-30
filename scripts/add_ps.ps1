C:\Marfa\venv\Scripts\python.exe -c "import pathlib; pathlib.Path(r'C:\Marfa\scripts\add_ps.ps1').write_text(r'''$ErrorActionPreference = 'Stop'
$path = 'C:\Marfa\core\agent.py'
$backup = 'C:\Marfa\core\agent.py.bak_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
Copy-Item $path $backup -Force
Write-Host '[1/5] Backup:' $backup

$lines = [System.IO.File]::ReadAllLines($path, [System.Text.Encoding]::UTF8)

# Find def _act
$actIdx = -1
for ($i = 0; $i -lt $lines.Length; $i++) {
    if ($lines[$i] -match '^\s+def _act\(self') { $actIdx = $i; break }
}
if ($actIdx -lt 0) { Write-Host '[!] _act not found'; exit 1 }
Write-Host '[2/5] _act at line' ($actIdx + 1)

# Find first if name == read_file/write_file after _act
$insertIdx = -1
for ($i = $actIdx + 1; $i -lt [Math]::Min($actIdx + 1000, $lines.Length); $i++) {
    if ($lines[$i] -match '^\s+if name == \"(read_file|write_file)\"') { $insertIdx = $i; break }
}
if ($insertIdx -lt 0) { Write-Host '[!] read_file/write_file if not found in _act'; exit 1 }
Write-Host '[3/5] insert before line' ($insertIdx + 1) ':' $lines[$insertIdx]

$psBlock = @(
    '        if name == \"powershell\":',
    '            from tools import powershell as _ps',
    '            _cmd = (args or {}).get(\"command\", \"\")',
    '            return Reply(_ps.run(_cmd), \"python\", \"powershell\")',
    ''
)

$newLines = @()
$newLines += $lines[0..($insertIdx - 1)]
$newLines += $psBlock
$newLines += $lines[$insertIdx..($lines.Length - 1)]

[System.IO.File]::WriteAllLines($path, $newLines, (New-Object System.Text.UTF8Encoding($false)))
Write-Host '[4/5] written'

$py = 'C:\Marfa\venv\Scripts\python.exe'
$compile = & $py -m py_compile $path 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host '[!] SYNTAX BROKEN - rollback'
    Write-Host $compile
    Copy-Item $backup $path -Force
    exit 1
}
Write-Host '[5/5] DONE. Syntax OK.'
''', encoding='utf-8'); print('created')"