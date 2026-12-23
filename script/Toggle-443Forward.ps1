#Requires -Version 5.1
<#
.SYNOPSIS
  Toggle the local wstunnel client that carries WireGuard.

  Not running -> add missing bypass routes, print OPEN, then keep this window
  attached to wstunnel so its log stays on screen.
  Already running -> stop wstunnel, disconnect WireGuard if it is still up,
  print CLOSED.

  Run from an Administrator PowerShell. If it is not elevated, it asks for UAC
  and continues in the new window.
#>

# ======================== USER CONFIG ========================
# Shared secret. Must match the VPS wstunnel --restrict-http-upgrade-path-prefix.
$PathPrefix = 'wg-mobile-2026-xK9mP2'

# Cloudflare entrance. Both A records are probed; only one whose TLS
# handshake actually finishes is used. TCP being open is not enough.
$SniHost = 'wg.datilan.com'
# Used only when its own TLS handshake succeeds. Right now nothing listens
# on this port, so a failed probe skips it instead of camping there.
$DirectIp  = '104.156.231.123'
$DirectSni = 'analy-wg.duckdns.org'
# Optional address to try first. Empty keeps the normal order.
$FixedRemote = ''
# How long a TLS probe may take before the address is skipped.
$ProbeTimeoutMs = 5000
# After "Doing TLS handshake", this many quiet seconds means TLS finished.
$HoldAfterTlsSec = 12
# After the first TCP attempt, give up if TLS is still not up.
# A path on this network needed about 10s before the handshake started.
$GiveUpSec = 22
# Once TLS has been up, wstunnel may reconnect by itself. If the TCP path
# is still failing after this many seconds, probe the other addresses.
$ReconnectGraceSec = 20
# If wstunnel dies after TLS came up (WireGuard toggle, one remote reset),
# restart that same address this many times before probing again.
$SamePathRetries = 3

$WstunnelExe = 'C:\wstunnel\wstunnel.exe'
$ListenSpec  = 'udp://39152:127.0.0.1:39152?timeout_sec=0'
$TunnelNames = @('windows', 'windows01', 'windows02')
$WireGuardDir = "$env:ProgramFiles\WireGuard"
# Used only when Windows shows no default gateway.
$FallbackGateway = '192.168.8.1'
# =============================================================

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:TlsCallback = $null
$script:CachedTargets = $null
$script:EntranceIps = @()
$script:TunnelInstalled = $false

function Test-IsAdministrator {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-WireGuardExe {
    foreach ($c in @(
        (Join-Path $WireGuardDir 'wireguard.exe'),
        "$env:ProgramFiles\WireGuard\wireguard.exe",
        "${env:ProgramFiles(x86)}\WireGuard\wireguard.exe"
    )) {
        if ($c -and (Test-Path -LiteralPath $c)) { return $c }
    }
    return $null
}

function ConvertTo-Ip64([string]$Ip) {
    $bytes = [System.Net.IPAddress]::Parse($Ip).GetAddressBytes()
    return ([int64]$bytes[0] * 16777216) + ([int64]$bytes[1] * 65536) + ([int64]$bytes[2] * 256) + [int64]$bytes[3]
}

function ConvertFrom-Ip64([int64]$Value) {
    return '{0}.{1}.{2}.{3}' -f ([int64](($Value -shr 24) -band 255)), ([int64](($Value -shr 16) -band 255)), ([int64](($Value -shr 8) -band 255)), ([int64]($Value -band 255))
}

function Get-PrefixMask([int]$Prefix) {
    if ($Prefix -le 0) { return [int64]0 }
    if ($Prefix -ge 32) { return [int64]4294967295 }
    $shift = 32 - $Prefix
    return (([int64]4294967295) -shr $shift) -shl $shift
}

function Get-CidrsExceptHost([string]$Cidr, [string]$ExceptIp) {
    $parts = $Cidr.Split('/')
    $base = ConvertTo-Ip64 $parts[0]
    $length = [int]$parts[1]
    $ipValue = ConvertTo-Ip64 $ExceptIp
    $mask = Get-PrefixMask $length
    if (($base -band $mask) -ne ($ipValue -band $mask)) { return @($Cidr) }
    if ($length -ge 32) { return @() }
    $kept = @()
    for ($i = $length; $i -lt 32; $i++) {
        $bit = [int64]1 -shl (31 - $i)
        if (($ipValue -band $bit) -ne 0) {
            $sibling = $base
            $base = $base -bor $bit
        } else {
            $sibling = $base -bor $bit
        }
        $sibling = $sibling -band (Get-PrefixMask ($i + 1))
        $kept += ('{0}/{1}' -f (ConvertFrom-Ip64 $sibling), ($i + 1))
    }
    return $kept
}

function Get-AllowedIpsExcept([string[]]$ExceptIps) {
    $cidrs = @('0.0.0.0/0')
    foreach ($exceptIp in $ExceptIps) {
        $next = @()
        foreach ($cidr in $cidrs) { $next += @(Get-CidrsExceptHost -Cidr $cidr -ExceptIp $exceptIp) }
        $cidrs = $next
    }
    return ($cidrs -join ', ')
}

function Get-ListenPort {
    if ($ListenSpec -match 'udp://(\d+):') { return $Matches[1] }
    return '39152'
}

function Find-TunnelConf([string]$Name) {
    $fileName = '{0}.conf' -f $Name
    $dirs = @(
        (Join-Path $env:USERPROFILE 'Desktop'),
        (Join-Path $env:USERPROFILE 'Documents'),
        (Join-Path $env:ProgramFiles 'WireGuard')
    )
    foreach ($dir in $dirs) {
        if (-not (Test-Path -LiteralPath $dir)) { continue }
        $hit = @(Get-ChildItem -LiteralPath $dir -Filter $fileName -Recurse -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1)
        if ($hit.Count -gt 0) { return [string]$hit[0].FullName }
    }
    return $null
}

function Repair-TunnelForForward {
    param([string]$Name, [string[]]$ExceptIps)
    # The WireGuard window owns this tunnel once it is up. Installing it again
    # returns exit 1 and the Connect button reports that an instance is already running.
    $already = Get-Service -Name "WireGuardTunnel`$$Name" -ErrorAction SilentlyContinue
    if ($already -and $already.Status -eq 'Running') { return $true }
    $path = Find-TunnelConf $Name
    if (-not $path) { return $false }
    $text = [IO.File]::ReadAllText($path)
    $endpoint = ''
    $allowed = ''
    if ($text -match '(?m)^Endpoint\s*=\s*(\S+)') { $endpoint = $Matches[1].Trim() }
    if ($text -match '(?m)^AllowedIPs\s*=\s*(.+)$') { $allowed = $Matches[1].Trim() }
    $localEp = '127.0.0.1:' + (Get-ListenPort)
    $needsEndpoint = $endpoint -ne $localEp
    $capturesEntrance = $allowed -match '(^|,\s*)0\.0\.0\.0/0(\s*,|$)'
    if (-not $needsEndpoint -and -not $capturesEntrance) { return $false }
    $wgExe = Get-WireGuardExe
    if (-not $wgExe) {
        Write-Host 'wireguard.exe not found, cannot retarget the tunnel' -ForegroundColor Yellow
        return $false
    }
    $updated = $text
    if ($text -match '(?m)^Endpoint\s*=') {
        $updated = [regex]::Replace($updated, '(?m)^Endpoint\s*=.*$', ('Endpoint = ' + $localEp))
    }
    if ($capturesEntrance) {
        $updated = [regex]::Replace($updated, '(?m)^AllowedIPs\s*=.*$', ('AllowedIPs = ' + (Get-AllowedIpsExcept $ExceptIps)))
    }
    $tempDir = Join-Path $env:TEMP '443forward-conf'
    New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
    # The file name is the tunnel service name. Keep it as windows / windows01 / windows02.
    $temp = Join-Path $tempDir ('{0}.conf' -f $Name)
    try {
        [IO.File]::WriteAllText($temp, $updated)
        if ($needsEndpoint) {
            Write-Host ("WireGuard {0} still points at {1}. Installing it toward {2}." -f $Name, $endpoint, $localEp) -ForegroundColor Yellow
        } else {
            Write-Host ("WireGuard {0} would capture the forward address. Opening that address outside the tunnel." -f $Name) -ForegroundColor Yellow
        }
        # wireguard.exe returns after the service has read the file. Deleting it first makes the install vanish.
        $installer = Start-Process -FilePath $wgExe -ArgumentList @('/installtunnelservice', $temp) -Wait -PassThru -WindowStyle Hidden
        $now = Get-Service -Name "WireGuardTunnel`$$Name" -ErrorAction SilentlyContinue
        if ($installer.ExitCode -ne 0 -and (-not $now -or $now.Status -ne 'Running')) {
            Write-Host ("WireGuard install exit {0}" -f $installer.ExitCode) -ForegroundColor Yellow
        }
    } finally {
        Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue
    }
    return $true
}

function Get-RunningWireGuardNames {
    $found = @()
    foreach ($name in $TunnelNames) {
        $svc = Get-Service -Name "WireGuardTunnel`$$name" -ErrorAction SilentlyContinue
        if ($svc -and $svc.Status -eq 'Running') { $found += $name }
    }
    return $found
}

function Get-WstunnelClientProcesses {
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -eq 'wstunnel.exe'
    })
    $matched = @($all | Where-Object {
        $_.CommandLine -and ($_.CommandLine -like "*$PathPrefix*")
    })
    if ($matched.Count -gt 0) { return $matched }
    return $all
}

function Get-LanGateway {
    # Phone hotspots use 172.20.10.1. Keeping only 192.168.* sent the tunnel
    # route to 192.168.8.1 after the phone was reconnected.
    $routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue)
    $lan = $routes | Where-Object {
        $_.NextHop -and $_.NextHop -ne '0.0.0.0' -and $_.InterfaceAlias -notmatch 'WireGuard|^windows'
    } | Sort-Object RouteMetric | Select-Object -First 1
    if ($lan -and $lan.NextHop) { return [string]$lan.NextHop }
    return $FallbackGateway
}

function Get-TunnelTargets {
    # Fixed order: optional pin, Cloudflare A records sorted, then the VPS itself.
    # Sorting avoids DNS flipping the "next" address back to the one that just failed.
    # Kept after the first good lookup: WireGuard can capture DNS before its handshake.
    if ($script:CachedTargets) { return @($script:CachedTargets) }
    $candidates = @()
    if (-not [string]::IsNullOrWhiteSpace($FixedRemote)) {
        $candidates += [pscustomobject]@{ Ip = $FixedRemote.Trim(); Sni = $SniHost }
    }
    try {
        $resolved = @(Resolve-DnsName -Name $SniHost -Type A -ErrorAction Stop |
            Where-Object { $_.Type -eq 'A' -and $_.IPAddress } |
            Select-Object -ExpandProperty IPAddress | Sort-Object)
        foreach ($ip in $resolved) {
            $candidates += [pscustomobject]@{ Ip = [string]$ip; Sni = $SniHost }
        }
    } catch {
        Write-Host ("DNS lookup for {0} failed: {1}" -f $SniHost, $_.Exception.Message) -ForegroundColor Yellow
    }
    $candidates += [pscustomobject]@{ Ip = $DirectIp; Sni = $DirectSni }
    $rows = @()
    $seen = @{}
    foreach ($c in $candidates) {
        if ([string]::IsNullOrWhiteSpace($c.Ip)) { continue }
        $ip = $c.Ip.Trim()
        if ($seen.ContainsKey($ip)) { continue }
        $seen[$ip] = $true
        $rows += [pscustomobject]@{ Ip = $ip; Sni = $c.Sni }
    }
    $cloud = @($rows | Where-Object { $_.Ip -ne $DirectIp })
    if ($cloud.Count -gt 0) { $script:CachedTargets = @($rows) }
    return @($rows)
}

function Initialize-TlsCallback {
    if ($script:TlsCallback) { return }
    if (-not ('ScriptTlsAccept' -as [type])) {
        Add-Type -TypeDefinition @'
using System.Net.Security;
using System.Security.Cryptography.X509Certificates;
public static class ScriptTlsAccept {
    public static bool Any(object sender, X509Certificate certificate, X509Chain chain, SslPolicyErrors sslPolicyErrors) {
        return true;
    }
}
'@
    }
    $script:TlsCallback = [System.Delegate]::CreateDelegate(
        [System.Net.Security.RemoteCertificateValidationCallback],
        [ScriptTlsAccept].GetMethod('Any'))
}

function Test-TlsEndpoint {
    # ok | tcp-timeout | refused | tcp-fail | tls-timeout | tls-fail
    param(
        [Parameter(Mandatory = $true)][string]$Ip,
        [Parameter(Mandatory = $true)][string]$Sni,
        [int]$TimeoutMs = $ProbeTimeoutMs
    )
    Initialize-TlsCallback
    $callback = $script:TlsCallback
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($Ip, 443, $null, $null)
        if (-not $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) { return 'tcp-timeout' }
        try {
            $client.EndConnect($iar)
        } catch {
            $inner = $_.Exception
            while ($inner.InnerException) { $inner = $inner.InnerException }
            $msg = [string]$inner.Message
            if ($msg -match '10061|Connection refused|积极拒绝') { return 'refused' }
            return 'tcp-fail'
        }
        $stream = $client.GetStream()
        $stream.ReadTimeout = $TimeoutMs
        $stream.WriteTimeout = $TimeoutMs
        $ssl = New-Object System.Net.Security.SslStream($stream, $false, $callback)
        $task = $ssl.AuthenticateAsClientAsync($Sni)
        $done = $false
        try {
            $done = $task.Wait($TimeoutMs)
        } catch {
            $inner = $_.Exception
            while ($inner.InnerException) { $inner = $inner.InnerException }
            $msg = [string]$inner.Message
            if ($msg -match 'timed out|timeout|超时') { return 'tls-timeout' }
            return 'tls-fail'
        }
        if (-not $done) { return 'tls-timeout' }
        if ($task.IsFaulted) { return 'tls-fail' }
        return 'ok'
    } catch {
        return 'tls-fail'
    } finally {
        try { $client.Close() } catch { }
    }
}

function Ensure-BypassRoute {
    param(
        [Parameter(Mandatory = $true)][string]$Ip,
        [Parameter(Mandatory = $true)][string]$Gateway
    )
    $existing = @(Get-NetRoute -DestinationPrefix "$Ip/32" -ErrorAction SilentlyContinue)
    foreach ($r in $existing) {
        if ([string]$r.NextHop -eq $Gateway) {
            Write-Host ("route exists: {0} via {1}" -f $Ip, $Gateway)
            return
        }
    }
    if ($existing.Count -gt 0) {
        Write-Host ("replacing route for {0}" -f $Ip) -ForegroundColor Yellow
        $prev = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & route.exe delete $Ip | Out-Null
        $ErrorActionPreference = $prev
    }
    Write-Host ("route add {0} mask 255.255.255.255 {1}" -f $Ip, $Gateway)
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & route.exe add $Ip mask 255.255.255.255 $Gateway
    $ErrorActionPreference = $prev
}

function Stop-WstunnelClients {
    $procs = @(Get-WstunnelClientProcesses)
    foreach ($p in $procs) {
        Write-Host ("stopping wstunnel pid {0}" -f $p.ProcessId)
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
    $deadline = (Get-Date).AddSeconds(8)
    do {
        if (@(Get-WstunnelClientProcesses).Count -eq 0) { return $true }
        Start-Sleep -Milliseconds 300
    } while ((Get-Date) -lt $deadline)
    return (@(Get-WstunnelClientProcesses).Count -eq 0)
}

function Get-SupervisorProcesses {
    $me = $PID
    return @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ProcessId -ne $me -and
        $_.CommandLine -and
        ($_.CommandLine -like '*Toggle-443Forward.ps1*')
    })
}

function Format-ProcessArg {
    param([string]$Value)
    if ($Value -notmatch '[\s"]') { return $Value }
    return '"' + ($Value.Replace('"', '\"')) + '"'
}

function Get-WgPeerStat {
    # Bytes and last handshake for the WireGuard peer aimed at this wstunnel.
    $wg = Join-Path $WireGuardDir 'wg.exe'
    if (-not (Test-Path -LiteralPath $wg)) { return $null }
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'SilentlyContinue'
    # "wg show all dump" puts the interface name in column 0, so the handshake
    # is no longer column 4 and this check never saw the peer.
    $raw = @()
    foreach ($name in $TunnelNames) {
        $chunk = @(& $wg show $name dump 2>$null)
        if ($chunk) { $raw += $chunk }
    }
    $ErrorActionPreference = $prev
    $fallback = $null
    foreach ($line in $raw) {
        $p = [string]$line -split "`t"
        if ($p.Count -lt 8) { continue }
        if ($p[4] -notmatch '^\d+$') { continue }
        $stat = [pscustomobject]@{
            Handshake = [int64]$p[4]
            Rx        = [int64]$p[5]
            Tx        = [int64]$p[6]
        }
        if ($p[2] -like '127.0.0.1:*') { return $stat }
        if (-not $fallback) { $fallback = $stat }
    }
    return $fallback
}

function Start-WstunnelClient {
    param(
        [Parameter(Mandatory = $true)][string]$Ip,
        [Parameter(Mandatory = $true)][string]$Sni
    )
    $parts = @(
        'client',
        '--no-color',
        '--http-upgrade-path-prefix', $PathPrefix,
        '--tls-sni-override', $Sni,
        '-H', "Host:$Sni",
        '--websocket-ping-frequency', '15s',
        '--connection-min-idle', '0',
        '--connection-retry-max-backoff', '15s',
        '-L', $ListenSpec,
        "wss://${Ip}:443"
    )
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $WstunnelExe
    $psi.Arguments = (($parts | ForEach-Object { Format-ProcessArg $_ }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    # NO_COLOR=1 makes wstunnel 11 reject --no-color. Some desktops set it, others do not.
    [void]$psi.EnvironmentVariables.Remove('NO_COLOR')
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    $proc.EnableRaisingEvents = $true
    [void]$proc.Start()
    return $proc
}

function Invoke-OneWstunnel {
    # Returns stop | retry | next
    param(
        [Parameter(Mandatory = $true)]$Target,
        [Parameter(Mandatory = $true)][string]$StopFile
    )
    # Lines are queued by the event thread and judged on this thread.
    # A shared hashtable was not visible to the event thread in time, so the
    # reset at 15:56 was ignored for about two minutes.
    $queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'
    $proc = Start-WstunnelClient -Ip $Target.Ip -Sni $Target.Sni
    $sid = [guid]::NewGuid().ToString('n')
    $onLine = {
        $line = $EventArgs.Data
        if ([string]::IsNullOrEmpty($line)) { return }
        $q = [System.Collections.Concurrent.ConcurrentQueue[string]]$Event.MessageData
        $q.Enqueue($line)
    }
    $null = Register-ObjectEvent -InputObject $proc -EventName OutputDataReceived -MessageData $queue -SourceIdentifier "wstunnel-out-$sid" -Action $onLine
    $null = Register-ObjectEvent -InputObject $proc -EventName ErrorDataReceived -MessageData $queue -SourceIdentifier "wstunnel-err-$sid" -Action $onLine
    $openings = 0
    $tlsFails = 0
    $established = $false
    $failover = $false
    $attemptAt = $null
    $tlsAt = $null
    $downSince = $null
    $lastFailAt = $null
    $wgNext = $null
    $wgMark = $null
    try {
        $proc.BeginOutputReadLine()
        $proc.BeginErrorReadLine()
        while (-not $proc.HasExited -and -not $failover) {
            if (Test-Path -LiteralPath $StopFile) { break }
            $line = ''
            while ($queue.TryDequeue([ref]$line)) {
                Write-Host $line
                $isFail = $line -match 'os error 10054|Timed out after \d+s doing the TLS handshake|Cannot connect to tcp endpoint|failed to get a connection to the server from the pool: TimedOut|10061|Connection refused|积极拒绝'
                if ($line -match 'Opening TCP connection') {
                    $openings++
                    if (-not $attemptAt) { $attemptAt = Get-Date }
                } elseif ($line -match 'Doing TLS handshake') {
                    if (-not $tlsAt) { $tlsAt = Get-Date }
                } elseif ($isFail) {
                    $lastFailAt = Get-Date
                    if ($line -match 'Timed out after \d+s doing the TLS handshake') { $tlsFails++ }
                    if (-not $established) {
                        if ($line -notmatch 'failed to get a connection to the server from the pool') { $failover = $true }
                    } elseif (-not $downSince) {
                        $downSince = Get-Date
                        Write-Host ("{0} dropped the TCP session. Leaving wstunnel to reconnect for {1}s." -f $Target.Ip, $ReconnectGraceSec) -ForegroundColor Yellow
                    }
                }
            }
            if ($tlsAt -and -not $established -and $tlsFails -eq 0 -and $openings -le 1) {
                if (((Get-Date) - $tlsAt).TotalSeconds -ge $HoldAfterTlsSec) {
                    $established = $true
                    Write-Host ("TLS is up on {0}. Holding this path." -f $Target.Ip) -ForegroundColor Green
                    [IO.File]::WriteAllText((Join-Path $env:TEMP 'Toggle-443Forward.last-ip'), $Target.Ip)
                    Install-ForwardTunnel
                }
            }
            if ($attemptAt -and -not $established) {
                if (((Get-Date) - $attemptAt).TotalSeconds -ge $GiveUpSec) { $failover = $true }
            }
            if ($established -and $downSince) {
                $quiet = $lastFailAt -and ((Get-Date) - $lastFailAt).TotalSeconds -ge $HoldAfterTlsSec
                if ($quiet) {
                    $downSince = $null
                    $lastFailAt = $null
                    Write-Host ("{0} reconnected." -f $Target.Ip) -ForegroundColor Green
                } elseif (((Get-Date) - $downSince).TotalSeconds -ge $ReconnectGraceSec) {
                    $failover = $true
                }
            }
            # wstunnel stays quiet when the WebSocket is half-open. WireGuard
            # then retries every 5s and almost nothing comes back.
            if ($established -and -not $downSince -and -not $failover) {
                if (-not $wgNext -or (Get-Date) -ge $wgNext) {
                    $wgNext = (Get-Date).AddSeconds(5)
                    $stat = Get-WgPeerStat
                    if ($stat) {
                        $unixNow = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
                        if ($stat.Handshake -eq 0) {
                            if ($tlsAt -and ((Get-Date) - $tlsAt).TotalSeconds -ge 15) {
                                Write-Host 'WireGuard has no handshake. Restarting the forward; the tunnel stays up.' -ForegroundColor Yellow
                                $failover = $true
                            }
                        } elseif (($unixNow - $stat.Handshake) -gt 150) {
                            Write-Host ("WireGuard handshake is {0}s old. Probing again." -f ($unixNow - $stat.Handshake)) -ForegroundColor Yellow
                            $failover = $true
                        }
                        if (-not $failover -and $wgMark -and ((Get-Date) - $wgMark.At).TotalSeconds -ge 20) {
                            $txd = $stat.Tx - $wgMark.Tx
                            $rxd = $stat.Rx - $wgMark.Rx
                            if ($txd -gt 500 -and $rxd -lt 250) {
                                Write-Host 'WireGuard is retrying handshakes and receiving nothing. Probing again.' -ForegroundColor Yellow
                                $failover = $true
                            }
                            $wgMark = [pscustomobject]@{ At = Get-Date; Tx = $stat.Tx; Rx = $stat.Rx }
                        } elseif (-not $wgMark) {
                            $wgMark = [pscustomobject]@{ At = Get-Date; Tx = $stat.Tx; Rx = $stat.Rx }
                        }
                    }
                }
            }
            Start-Sleep -Milliseconds 300
        }
    } finally {
        if (-not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            $null = $proc.WaitForExit(4000)
        }
        # A dropped path restarts wstunnel. WireGuard stays connected so it can
        # handshake again. It is removed only when this script itself stops.
        Unregister-Event -SourceIdentifier "wstunnel-out-$sid" -ErrorAction SilentlyContinue
        Unregister-Event -SourceIdentifier "wstunnel-err-$sid" -ErrorAction SilentlyContinue
        Get-Job -Name "wstunnel-out-$sid","wstunnel-err-$sid" -ErrorAction SilentlyContinue | Remove-Job -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $StopFile) { return 'stop' }
    if ($failover) {
        if ($established) {
            Write-Host ("{0} dropped. Reconnecting this address." -f $Target.Ip) -ForegroundColor Yellow
            return 'retry'
        }
        Write-Host ("{0} still down after the reconnect wait (openings={1}, tls-timeout={2}). Trying the next address." -f $Target.Ip, $openings, $tlsFails) -ForegroundColor Yellow
        return 'next'
    }
    # Process exited without a connect failure. A WireGuard toggle resets the
    # local UDP socket and makes wstunnel quit; that path itself may still be good.
    if ($established) {
        Write-Host ("{0} dropped after TLS. Restarting this path." -f $Target.Ip) -ForegroundColor Yellow
        return 'retry'
    }
    Write-Host ("{0} exited before TLS. Probing again." -f $Target.Ip) -ForegroundColor Yellow
    return 'next'
}

function Invoke-WstunnelSupervisor {
    param(
        [Parameter(Mandatory = $true)][string]$Gateway,
        [Parameter(Mandatory = $true)][string]$StopFile
    )
    while ($true) {
        if (Test-Path -LiteralPath $StopFile) { return }
        $targets = @(Get-TunnelTargets)
        if ($targets.Count -eq 0) {
            Write-Host 'No path to try. Retrying in 5s.' -ForegroundColor Yellow
            Start-Sleep -Seconds 5
            continue
        }
        $pinFile = Join-Path $env:TEMP 'Toggle-443Forward.last-ip'
        if (Test-Path -LiteralPath $pinFile) {
            $pin = ([IO.File]::ReadAllText($pinFile)).Trim()
            $hit = @($targets | Where-Object { $_.Ip -eq $pin })
            if ($hit.Count -eq 1) {
                $targets = @($hit) + @($targets | Where-Object { $_.Ip -ne $pin })
                Write-Host ("first address is the last one that stayed up: {0}" -f $pin)
            }
        }
        foreach ($t in $targets) { Ensure-BypassRoute -Ip $t.Ip -Gateway $Gateway }
        $found = $false
        foreach ($t in $targets) {
            if (Test-Path -LiteralPath $StopFile) { return }
            $probe = Test-TlsEndpoint -Ip $t.Ip -Sni $t.Sni
            Write-Host ("probe {0} [{1}] {2}" -f $t.Ip, $t.Sni, $probe)
            if ($probe -ne 'ok') { continue }
            $found = $true
            $retries = 0
            $result = 'next'
            while ($true) {
                if (Test-Path -LiteralPath $StopFile) { return }
                Write-Host ("wstunnel -> {0}  SNI {1}" -f $t.Ip, $t.Sni)
                $result = Invoke-OneWstunnel -Target $t -StopFile $StopFile
                if ($result -eq 'stop') { return }
                if ($result -eq 'retry' -and $retries -lt $SamePathRetries) {
                    $retries++
                    Start-Sleep -Seconds 1
                    continue
                }
                break
            }
            if ($result -eq 'retry') { break }
        }
        if (-not $found) {
            Write-Host 'No path completed TLS. Retrying in 5s.' -ForegroundColor Yellow
            Start-Sleep -Seconds 5
            continue
        }
        Start-Sleep -Seconds 1
    }
}

function Release-ForwardTunnel {
    $running = @(Get-RunningWireGuardNames)
    if ($running.Count -eq 0) {
        $script:TunnelInstalled = $false
        return
    }
    Write-Host 'VPS path is down. Removing the tunnel so normal Wi-Fi keeps working.' -ForegroundColor Yellow
    Disconnect-WireGuardTunnels -Names $running -WireGuardExe (Get-WireGuardExe) | Out-Null
    $script:TunnelInstalled = $false
}

function Install-ForwardTunnel {
    if ($script:TunnelInstalled) { return }
    $ips = @($script:EntranceIps)
    if ($ips.Count -eq 0) { return }
    foreach ($name in $TunnelNames) {
        Repair-TunnelForForward -Name $name -ExceptIps $ips | Out-Null
    }
    if (@(Get-RunningWireGuardNames).Count -gt 0) { $script:TunnelInstalled = $true }
}

function Disconnect-WireGuardTunnels {
    param([string[]]$Names, [string]$WireGuardExe)
    $ok = $true
    foreach ($name in $Names) {
        Write-Host ("disconnect WireGuard: {0}" -f $name)
        if (-not $WireGuardExe) {
            Write-Host 'wireguard.exe not found' -ForegroundColor Yellow
            $ok = $false
            continue
        }
        $prev = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $WireGuardExe /uninstalltunnelservice $name 2>&1 | Out-Host
        $ErrorActionPreference = $prev
        $deadline = (Get-Date).AddSeconds(8)
        $gone = $false
        do {
            $svc = Get-Service -Name "WireGuardTunnel`$$name" -ErrorAction SilentlyContinue
            if (-not $svc -or $svc.Status -ne 'Running') { $gone = $true; break }
            Start-Sleep -Milliseconds 300
        } while ((Get-Date) -lt $deadline)
        if (-not $gone) { $ok = $false }
    }
    return $ok
}

if (-not (Test-IsAdministrator)) {
    Write-Host 'Requesting Administrator (route and WireGuard need it)...' -ForegroundColor Yellow
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList @(
        '-NoExit', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath
    )
    exit 0
}

if (-not (Test-Path -LiteralPath $WstunnelExe)) {
    Write-Host ("wstunnel not found: {0}" -f $WstunnelExe) -ForegroundColor Red
    exit 1
}

$StopFile = Join-Path $env:TEMP 'Toggle-443Forward.stop'
$clients = @(Get-WstunnelClientProcesses)
$supervisors = @(Get-SupervisorProcesses)
$wgRunning = @(Get-RunningWireGuardNames)

if ($clients.Count -gt 0 -or $supervisors.Count -gt 0) {
    New-Item -ItemType File -Path $StopFile -Force | Out-Null
    foreach ($sup in $supervisors) {
        Write-Host ("stopping supervisor pid {0}" -f $sup.ProcessId)
        Stop-Process -Id $sup.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Stop-WstunnelClients | Out-Null
    if ($wgRunning.Count -gt 0) {
        $wgExe = Get-WireGuardExe
        Disconnect-WireGuardTunnels -Names $wgRunning -WireGuardExe $wgExe | Out-Null
    }
    Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
    Write-Host 'Now the 443 port forward is Closed -_-' -ForegroundColor Red
    exit 0
}

Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
$gateway = Get-LanGateway
$targets = @(Get-TunnelTargets)

Write-Host ("gateway: {0}" -f $gateway)
foreach ($t in $targets) {
    Ensure-BypassRoute -Ip $t.Ip -Gateway $gateway
}

$script:EntranceIps = @($targets | ForEach-Object { $_.Ip })

Write-Host 'Now the 443 port forward is OPEN ^_^' -ForegroundColor Red
$pathText = ($targets | ForEach-Object { '{0} [{1}]' -f $_.Ip, $_.Sni }) -join ', '
Write-Host ("Paths: {0}" -f $pathText)
$wgRunning = @(Get-RunningWireGuardNames)
if ($wgRunning.Count -eq 0) {
    Write-Host 'The script connects WireGuard after the forward is up. The Connect button is not needed.' -ForegroundColor Yellow
}

try {
    Invoke-WstunnelSupervisor -Gateway $gateway -StopFile $StopFile
} finally {
    Release-ForwardTunnel
    if (Test-Path -LiteralPath $StopFile) {
        Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
    }
}
exit 0
