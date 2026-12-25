# Find a tool of the virtual environment: .venv/Scripts on Windows, .venv/bin on macOS and Linux.
function Get-VenvTool([string]$Root, [string]$Name) {
  foreach ($dir in 'Scripts', 'bin') {
    foreach ($file in @("$Name.exe", $Name)) {
      $path = Join-Path (Join-Path (Join-Path $Root '.venv') $dir) $file
      if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
    }
  }
  throw "There is no $Name in the virtual environment under $Root. Make the environment first (see the README)."
}
