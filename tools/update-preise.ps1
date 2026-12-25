# Holt aktuelle Preise von poe.ninja und schreibt data/prices.js.
# Hoechstens ein Abruf pro Stunde (poe.ninja erneuert PoE2-Preise etwa stuendlich).
# Aufruf:  update-preise.ps1 [-Force] [-League "Name"]
param([switch]$Force, [string]$League = "")
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "fenster.ps1")
$root = Split-Path -Parent $PSScriptRoot
$out  = Join-Path $root "data\prices.js"
$utf8 = New-Object System.Text.UTF8Encoding($false)
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

if (-not $Force -and (Test-Path $out)) {
  $age = ((Get-Date) - (Get-Item $out).LastWriteTime).TotalMinutes
  if ($age -lt 60) { Write-Host ("Preise sind {0:N0} Minuten alt, kein neuer Abruf noetig." -f $age); exit 0 }
}

# Drei Versuche, damit ein kurzer Aussetzer keine Kategorie kostet.
function Get-Json([string]$url) {
  for ($versuch = 1; ; $versuch++) {
    $wc = New-Object System.Net.WebClient
    $wc.Encoding = [System.Text.Encoding]::UTF8
    $wc.Headers.Add("User-Agent", "poe2-item-reference/1.0 (personal tool)")
    try { return ($wc.DownloadString($url) | ConvertFrom-Json) }
    catch { if ($versuch -ge 3) { throw }; Start-Sleep -Seconds (5 * $versuch) }
    finally { $wc.Dispose() }
  }
}

$api = "https://poe.ninja/poe2/api/economy"
$exchange = "Currency","Fragments","Abyss","UncutGems","LineageSupportGems","Essences","SoulCores","Idols","Runes","Ritual","Expedition","Delirium","Breach","Verisium","Forgemarks"
$stash    = "UniqueWeapons","UniqueArmours","UniqueAccessories","UniqueFlasks","UniqueCharms","UniqueJewels","UniqueSanctumRelics","UniqueTablets","PrecursorTablets"

try {
  # Erster Eintrag der Liste ist immer die aktuelle Challenge-Liga.
  if (-not $League) { $League = @(Get-Json "$api/leagues")[0].id }
  Write-Host "Liga: $League"
  $l = [Uri]::EscapeDataString($League)
  $lines = New-Object System.Collections.ArrayList
  $rates = $null; $failed = @()

  foreach ($type in ($exchange + $stash)) {
    $isEx = $exchange -contains $type
    $path = if ($isEx) { "exchange/current/overview" } else { "stash/current/item/overview" }
    try { $d = Get-Json "$api/${path}?league=$l&type=$type" }
    catch { $failed += $type; Write-Host "  $type : nicht erreichbar"; continue }
    # Alles auf Divine Orbs umrechnen, egal in welcher Waehrung poe.ninja gerade rechnet.
    $toDiv = if ($d.core.primary -eq "divine") { 1.0 } else { [double]$d.core.rates.divine }
    if ($type -eq "Currency") {
      $rates = [ordered]@{
        exalted = if ($d.core.primary -eq "exalted") { 1 / $toDiv } else { [double]$d.core.rates.exalted / $toDiv }
        chaos   = if ($d.core.primary -eq "chaos")   { 1 / $toDiv } else { [double]$d.core.rates.chaos / $toDiv }
      }
    }
    $names = @{}; foreach ($i in $d.items) { $names[$i.id] = $i }
    foreach ($x in $d.lines) {
      if ($isEx) { $meta = $names[$x.id]; $n = $meta.name; $img = $meta.image; $sp = $x.sparkline; $vol = [double]$x.volumePrimaryValue * $toDiv }
      else       { $n = $x.name; $img = $x.icon; $sp = $x.sparkLine; $vol = $x.listingCount }
      if (-not $n) { continue }
      $o = [ordered]@{ t = $type; n = $n; p = [double]$x.primaryValue * $toDiv; v = $vol; c = $sp.totalChange; s = @($sp.data); i = $img }
      if (-not $isEx) { $o.b = $x.baseType; if ($x.variant) { $o.r = $x.variant }; if ($x.corrupted) { $o.k = 1 } }
      [void]$lines.Add($o)
    }
    Start-Sleep -Milliseconds 300
  }
  if ($lines.Count -lt 300 -or -not $rates) { throw "Zu wenige Daten erhalten ($($lines.Count) Eintraege)." }

  $res = [ordered]@{ league = $League; updated = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"); rates = $rates; failed = @($failed); lines = $lines }
  $tmp = "$out.tmp"
  [IO.File]::WriteAllText($tmp, "window.PRICES=" + ($res | ConvertTo-Json -Depth 6 -Compress) + ";`n", $utf8)
  Move-Item -Force $tmp $out
  Write-Host "$($lines.Count) Preise gespeichert."
} catch {
  # Bei Fehlern bleibt die alte Preisdatei unveraendert.
  Write-Host "Preis-Update fehlgeschlagen: $($_.Exception.Message)"
  Write-Host "Die Seite zeigt den letzten gespeicherten Stand."
  exit 1
}
