# One-click backlink setup for harmony-business-intelligence.xyz
#
# Run it from a normal PowerShell window or double-click SETUP_BACKLINKS.bat.
# It asks only for the channels you want, checks every token against the live
# API, saves it to F:\gomasterg\ClaudeAgent\.env, then prints the state.
#
# Why this matters: syndication is the only backlink source that can run fully
# automatically. Each article you publish is then re-posted with a canonical
# link on the platforms below, which is 2-3 new referring pages per article.
#
# Free options (start with Dev.to + Mastodon):
#   Dev.to   https://dev.to/settings/extensions -> "DEV Community API Keys"
#   Mastodon https://mastodon.social/settings/applications -> new app, read+write
#   Hashnode https://hashnode.com/settings/developer -> personal access token
#   Telegram create a bot with @BotFather, then get your chat id
#
# LinkedIn needs the OAuth flow in linkedin_auth.py (client id/secret already
# in .env), so this script only reports its status.

param([switch]$Silent)

$ErrorActionPreference = "Continue"
$here = $PSScriptRoot
$root = Split-Path $here -Parent
$envDir = Split-Path $root -Parent                     # ClaudeAgent\
$envFile = Join-Path $envDir ".env"
$python = Join-Path $envDir ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

function Read-EnvFile {
    if (-not (Test-Path $envFile)) { return @() }
    return @(Get-Content -LiteralPath $envFile -Encoding UTF8)
}

function Save-EnvValue([string]$key, [string]$value) {
    $lines = Read-EnvFile
    $found = $false
    $out = foreach ($line in $lines) {
        if ($line -match "^\s*$([regex]::Escape($key))\s*=") {
            $found = $true
            "$key=$value"
        } else { $line }
    }
    if (-not $found) { $out += "$key=$value" }
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllLines($envFile, [string[]]$out, $utf8)
}

function Ask([string]$label, [string]$current) {
    if ($Silent) { return "" }
    $hint = if ($current) { " [Enter keeps current]" } else { "" }
    return (Read-Host "$label$hint").Trim()
}

function Test-DevTo([string]$key) {
    try {
        $r = Invoke-RestMethod -Uri "https://dev.to/api/users/me" -Headers @{ "api-key" = $key } -TimeoutSec 25
        return "OK as $($r.username)"
    } catch { return "FAILED: $($_.Exception.Message)" }
}

function Test-Hashnode([string]$token) {
    try {
        $body = @{ query = "query { me { username } }" } | ConvertTo-Json
        $r = Invoke-RestMethod -Uri "https://gql.hashnode.com" -Method Post -Body $body `
            -ContentType "application/json" -Headers @{ Authorization = $token } -TimeoutSec 25
        return "OK as $($r.data.me.username)"
    } catch { return "FAILED: $($_.Exception.Message)" }
}

function Test-Mastodon([string]$instance, [string]$token) {
    try {
        $r = Invoke-RestMethod -Uri "$($instance.TrimEnd('/'))/api/v1/accounts/verify_credentials" `
            -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 25
        return "OK as @$($r.acct) on $instance"
    } catch { return "FAILED: $($_.Exception.Message)" }
}

function Test-Telegram([string]$token, [string]$chat) {
    try {
        $r = Invoke-RestMethod -Uri "https://api.telegram.org/bot$token/getMe" -TimeoutSec 25
        if (-not $chat) { return "bot OK (@$($r.result.username)); chat id missing" }
        return "OK bot @$($r.result.username), chat $chat"
    } catch { return "FAILED: $($_.Exception.Message)" }
}

Write-Host ""
Write-Host "=== Harmony backlink setup ===" -ForegroundColor Cyan
Write-Host "Tokens are written to: $envFile"
Write-Host "Press Enter to skip any channel."
Write-Host ""

# Dev.to
$devto = Ask "Dev.to API key" ""
if ($devto) {
    $check = Test-DevTo $devto
    Write-Host "  Dev.to -> $check"
    if ($check -like "OK*") { Save-EnvValue "DEVTO_API_KEY" $devto }
}

# Mastodon
$inst = Ask "Mastodon instance (e.g. https://mastodon.social)" ""
$mtok = ""
if ($inst) { $mtok = Ask "Mastodon access token" "" }
if ($inst -and $mtok) {
    $check = Test-Mastodon $inst $mtok
    Write-Host "  Mastodon -> $check"
    if ($check -like "OK*") {
        Save-EnvValue "MASTODON_INSTANCE" $inst.TrimEnd("/")
        Save-EnvValue "MASTODON_TOKEN" $mtok
    }
}

# Hashnode
$htok = Ask "Hashnode personal access token" ""
$hpub = ""
if ($htok) { $hpub = Ask "Hashnode publication id" "" }
if ($htok -and $hpub) {
    $check = Test-Hashnode $htok
    Write-Host "  Hashnode -> $check"
    if ($check -like "OK*") {
        Save-EnvValue "HASHNODE_TOKEN" $htok
        Save-EnvValue "HASHNODE_PUBLICATION_ID" $hpub
    }
}

# Telegram
$ttok = Ask "Telegram bot token" ""
$tchat = ""
if ($ttok) { $tchat = Ask "Telegram chat id (e.g. @yourchannel or -100...)" "" }
if ($ttok -and $tchat) {
    $check = Test-Telegram $ttok $tchat
    Write-Host "  Telegram -> $check"
    if ($check -like "OK*") {
        Save-EnvValue "TELEGRAM_BOT_TOKEN" $ttok
        Save-EnvValue "TELEGRAM_CHAT_ID" $tchat
    }
}

Write-Host ""
Write-Host "=== Current channel status ===" -ForegroundColor Cyan
Push-Location $root
& $python "$here\backlinks.py" --status
& $python "$here\backlinks.py" --queue
Pop-Location

Write-Host ""
Write-Host "Done. The next daily run will syndicate every new article automatically." -ForegroundColor Green
Write-Host "Manual directory targets are in reports\backlink_queue_*.md (30 sites, top ones first)."
if (-not $Silent) { Read-Host "Press Enter to close" | Out-Null }
