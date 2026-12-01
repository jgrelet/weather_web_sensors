param([Parameter(Mandatory=$true)][string]$RequestPath,[Parameter(Mandatory=$true)][string]$ResponsePath)
$ErrorActionPreference = 'Stop'
$endpoint = 'http://127.0.0.1:27182/mcp'
$headers = @{Accept='application/json, text/event-stream'}
$init = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"Codex-BME680","version":"1.0"}}}'
$response = Invoke-WebRequest -Uri $endpoint -Method Post -ContentType 'application/json' -Headers $headers -Body $init -UseBasicParsing -TimeoutSec 20
$headers['Mcp-Session-Id'] = [string](@($response.Headers['Mcp-Session-Id'])[0])
$null = Invoke-WebRequest -Uri $endpoint -Method Post -ContentType 'application/json' -Headers $headers -Body '{"jsonrpc":"2.0","method":"notifications/initialized"}' -UseBasicParsing -TimeoutSec 20
$requests = [System.IO.File]::ReadAllText($RequestPath) | ConvertFrom-Json
$results = @()
foreach ($request in @($requests)) {
    $body = $request | ConvertTo-Json -Depth 50 -Compress
    $response = Invoke-WebRequest -Uri $endpoint -Method Post -ContentType 'application/json; charset=utf-8' -Headers $headers -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -UseBasicParsing -TimeoutSec 240
    $results += ($response.Content | ConvertFrom-Json)
}
$json = ConvertTo-Json -InputObject $results -Depth 80
[System.IO.File]::WriteAllText($ResponsePath,$json,[System.Text.UTF8Encoding]::new($false))
'Response saved: ' + $ResponsePath
