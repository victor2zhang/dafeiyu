# 在当前 PowerShell 会话里启用本机代理。用法：. .\scripts\proxy-env.ps1
$proxy = if ($env:DSH_PROXY) { $env:DSH_PROXY } else { 'http://127.0.0.1:7890' }
$env:HTTP_PROXY = $proxy
$env:HTTPS_PROXY = $proxy
$env:ALL_PROXY = $proxy

$open = Test-NetConnection -ComputerName 127.0.0.1 -Port 7890 -InformationLevel Quiet -WarningAction SilentlyContinue
if ($open) {
  Write-Host "代理已启用: $proxy" -ForegroundColor Green
} else {
  Write-Host "警告: 127.0.0.1:7890 没有在监听，代理可能不可用（Clash 没开？）" -ForegroundColor Yellow
}
