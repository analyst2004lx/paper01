#Requires -Version 5.1
<#
.SYNOPSIS
  诊断并修复「能连上 Wi-Fi，但显示无 Internet、网页打不开」。

  按层检查：本机回环、无线网卡、本机地址、默认网关、公网、DNS、代理/Hosts、网页和 Windows 联网检测。
  某一层失败时只处理这一层，修好后再测下一层。需要管理员权限；若当前不是管理员，会弹出 UAC。
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$LogDir = Join-Path $PSScriptRoot 'logs'
$LogFile = Join-Path $LogDir ('Repair-WifiNoInternet-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
$script:NeedReboot = $false
$script:Wifi = $null
$script:Steps = New-Object System.Collections.Generic.List[object]

function Write-Log {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Message,
        [ValidateSet('INFO', 'WARN', 'ERROR', 'OK')][string]$Level = 'INFO'
    )
    if ([string]::IsNullOrWhiteSpace($Message)) { return }
    $line = '[{0}] [{1}] {2}' -f (Get-Date -Format 'HH:mm:ss'), $Level, $Message
    switch ($Level) {
        'WARN'  { Write-Host $line -ForegroundColor Yellow }
        'ERROR' { Write-Host $line -ForegroundColor Red }
        'OK'    { Write-Host $line -ForegroundColor Green }
        default { Write-Host $line }
    }
    try {
        if (-not (Test-Path -LiteralPath $LogDir)) {
            New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
        }
        Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    } catch { }
}

function Add-Step {
    param([string]$Name, [string]$Result, [string]$Detail)
    $script:Steps.Add([pscustomobject]@{
        Name   = $Name
        Result = $Result
        Detail = $Detail
    }) | Out-Null
}

function Test-IsAdministrator {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-PingDetail {
    param(
        [Parameter(Mandatory = $true)][string]$Target,
        [int]$Count = 2
    )
    Write-Log ("ping {0} （{1} 次）" -f $Target, $Count)
    $lines = @(& ping.exe -n $Count -w 1000 $Target)
    foreach ($line in $lines) { Write-Log ([string]$line) }
    $text = $lines -join "`n"
    $kind = 'fail'
    if ($LASTEXITCODE -eq 0) { $kind = 'ok' }
    elseif ($text -match '一般故障|General failure') { $kind = 'general' }
    elseif ($text -match '请求超时|timed out') { $kind = 'timeout' }
    elseif ($text -match '无法访问目标主机|unreachable') { $kind = 'unreachable' }
    return [pscustomobject]@{ Ok = ($kind -eq 'ok'); Kind = $kind }
}

function Test-PingHost {
    param(
        [Parameter(Mandatory = $true)][string]$Target,
        [int]$Count = 2
    )
    return (Invoke-PingDetail -Target $Target -Count $Count).Ok
}

function Test-SameSubnet {
    param([string]$Ip, [int]$PrefixLength, [string]$Other)
    $left = [System.Net.IPAddress]::Parse($Ip).GetAddressBytes()
    $right = [System.Net.IPAddress]::Parse($Other).GetAddressBytes()
    $bits = $PrefixLength
    for ($i = 0; $i -lt 4 -and $bits -gt 0; $i++) {
        $take = [Math]::Min(8, $bits)
        $mask = [byte]((0xFF -shl (8 - $take)) -band 0xFF)
        if (($left[$i] -band $mask) -ne ($right[$i] -band $mask)) { return $false }
        $bits -= $take
    }
    return $true
}

function Get-NetworkPrefixText {
    param([string]$Ip, [int]$PrefixLength)
    $bytes = [System.Net.IPAddress]::Parse($Ip).GetAddressBytes()
    $bits = $PrefixLength
    for ($i = 0; $i -lt 4; $i++) {
        $take = [Math]::Min(8, [Math]::Max(0, $bits))
        $mask = if ($take -eq 0) { [byte]0 } else { [byte]((0xFF -shl (8 - $take)) -band 0xFF) }
        $bytes[$i] = $bytes[$i] -band $mask
        $bits -= 8
    }
    return ('{0}.{1}.{2}.{3}/{4}' -f $bytes[0], $bytes[1], $bytes[2], $bytes[3], $PrefixLength)
}

function Test-TcpPort {
    param(
        [Parameter(Mandatory = $true)][string]$Ip,
        [int]$Port = 443,
        [int]$TimeoutMs = 4000
    )
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($Ip, $Port, $null, $null)
        if (-not $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) { return $false }
        try { $client.EndConnect($iar) } catch { return $false }
        return $client.Connected
    } catch {
        return $false
    } finally {
        try { $client.Close() } catch { }
    }
}

function Get-WifiAdapters {
    $list = @(Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object {
        $desc = [string]$_.InterfaceDescription
        $name = [string]$_.Name
        $_.NdisPhysicalMedium -eq 'Native802_11' -or
        $desc -match 'Wi-Fi|WiFi|Wireless|WLAN|802\.11' -or
        $name -match 'WLAN|Wi-Fi|WiFi|无线'
    })
    return $list
}

function Get-ConnectedWifi {
    $up = @(Get-WifiAdapters | Where-Object { $_.Status -eq 'Up' } | Sort-Object InterfaceMetric)
    if ($up.Count -gt 0) { return $up[0] }
    return $null
}

function Get-WifiGateway {
    param([int]$InterfaceIndex)
    $cfg = Get-NetIPConfiguration -InterfaceIndex $InterfaceIndex -ErrorAction SilentlyContinue
    if ($cfg -and $cfg.IPv4DefaultGateway) {
        $hops = @($cfg.IPv4DefaultGateway | Where-Object { $_.NextHop })
        if ($hops.Count -gt 0) { return [string]$hops[0].NextHop }
    }
    $route = @(Get-NetRoute -InterfaceIndex $InterfaceIndex -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1)
    if ($route.Count -gt 0 -and $route[0].NextHop -and $route[0].NextHop -ne '0.0.0.0') {
        return [string]$route[0].NextHop
    }
    return $null
}

function Get-WifiIPv4 {
    param([int]$InterfaceIndex)
    $addr = @(Get-NetIPAddress -InterfaceIndex $InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -and $_.IPAddress -notlike '127.*' })
    if ($addr.Count -eq 0) { return $null }
    return [string]$addr[0].IPAddress
}

function Repair-TcpStack {
    Write-Log '正在重置 Winsock 和 IP 栈。重启电脑后才会生效。' -Level WARN
    & netsh.exe winsock reset | ForEach-Object { Write-Log $_ }
    & netsh.exe int ip reset | ForEach-Object { Write-Log $_ }
    $script:NeedReboot = $true
}

function Repair-Dhcp {
    param([string]$Alias, [int]$InterfaceIndex)
    Write-Log '本机没有可用的 IPv4 地址（未获取，或是 169.254 自动私有地址）。正在重新获取 DHCP。' -Level WARN
    try { Set-NetIPInterface -InterfaceIndex $InterfaceIndex -AddressFamily IPv4 -Dhcp Enabled -ErrorAction Stop } catch {
        Write-Log ("打开 DHCP 失败: {0}" -f $_.Exception.Message) -Level WARN
    }
    try { Set-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -ResetServerAddresses -ErrorAction SilentlyContinue } catch { }
    try { Restart-Service -Name Dhcp -Force -ErrorAction Stop; Write-Log '已重启 DHCP Client 服务' } catch {
        Write-Log ("重启 DHCP 服务失败: {0}" -f $_.Exception.Message) -Level WARN
    }
    & ipconfig.exe /release $Alias | ForEach-Object { Write-Log $_ }
    Start-Sleep -Seconds 2
    & ipconfig.exe /renew $Alias | ForEach-Object { Write-Log $_ }
    Start-Sleep -Seconds 3
}

function Stop-NetworkHijack {
    $procs = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ProcessName -match 'LetsVPN|letsvpn|LetsPRO|Clash|wireguard|v2ray|xray|sing-box|openvpn|outline|Netch|SSTap|sstap|trojan|hysteria'
    })
    foreach ($p in $procs) {
        Write-Log ("结束占用网卡的进程: {0} (pid {1})" -f $p.ProcessName, $p.Id) -Level WARN
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    }
    $svcs = @(Get-Service -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -match 'WireGuard|LetsVPN|Clash|OpenVPN|Wintun' -or $_.DisplayName -match 'WireGuard|LetsVPN|Clash|快连|Outline|OpenVPN'
    })
    $wgExe = Join-Path $env:ProgramFiles 'WireGuard\wireguard.exe'
    foreach ($svc in $svcs) {
        Write-Log ("处理网络服务: {0}，状态 {1}" -f $svc.Name, $svc.Status) -Level WARN
        if ($svc.Name -like 'WireGuardTunnel$*' -and (Test-Path -LiteralPath $wgExe)) {
            $tunnel = $svc.Name -replace '^WireGuardTunnel\$', ''
            & $wgExe /uninstalltunnelservice $tunnel | ForEach-Object { Write-Log $_ }
        } elseif ($svc.Status -eq 'Running') {
            Stop-Service -Name $svc.Name -Force -ErrorAction SilentlyContinue
            try { Set-Service -Name $svc.Name -StartupType Manual -ErrorAction Stop } catch { }
        }
    }
}

function Repair-LocalSendPath {
    param($Adapter, [string]$Gateway)
    Write-Log 'ping 返回「一般故障」：数据包没有离开本机。这不是路由器不回答，而是本机路由、地址或过滤驱动拒绝发送。' -Level WARN
    Stop-NetworkHijack
    $idx = $Adapter.ifIndex
    $addr = @(Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -and $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' })
    if ($addr.Count -eq 0) { return }
    $localIp = [string]$addr[0].IPAddress
    $prefixLen = [int]$addr[0].PrefixLength
    Write-Log ("本机 {0}/{1}，网关 {2}，地址状态 {3}" -f $localIp, $prefixLen, $Gateway, $addr[0].AddressState)
    if ([string]$addr[0].AddressState -ne 'Preferred') {
        Write-Log '地址不是 Preferred。重复地址检测卡住时，系统会留着这个 IP 但拒绝发送。正在重新获取。' -Level WARN
        & netsh.exe interface ipv4 set interface "$($Adapter.Name)" dadtransmits=0 | ForEach-Object { Write-Log $_ }
        Repair-Dhcp -Alias $Adapter.Name -InterfaceIndex $idx
        $fresh = Get-ConnectedWifi
        if ($fresh) {
            $Adapter = $fresh
            $idx = $Adapter.ifIndex
            $addr = @(Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -and $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' })
            if ($addr.Count -gt 0) {
                $localIp = [string]$addr[0].IPAddress
                $prefixLen = [int]$addr[0].PrefixLength
                $gwNow = Get-WifiGateway -InterfaceIndex $idx
                if ($gwNow) { $Gateway = $gwNow }
                Write-Log ("重新获取后: {0}/{1}，状态 {2}" -f $localIp, $prefixLen, $addr[0].AddressState)
            }
        }
    }
    $ipif = Get-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue
    if ($ipif) {
        Write-Log ("IPv4 接口状态: {0}，DHCP={1}，跃点={2}" -f $ipif.ConnectionState, $ipif.Dhcp, $ipif.InterfaceMetric)
    }
    try {
        Write-Log '通往网关的路由:'
        Find-NetRoute -RemoteIPAddress $Gateway -ErrorAction Stop |
            Select-Object InterfaceAlias, DestinationPrefix, NextHop, RouteMetric |
            Format-Table -AutoSize | Out-String | ForEach-Object { Write-Log $_ }
    } catch {
        Write-Log ("查不到通往网关的路由: {0}" -f $_.Exception.Message) -Level WARN
    }

    if ($addr[0].SkipAsSource) {
        Write-Log '这块地址被标成 SkipAsSource，系统发不出以它为源的包。正在改回。' -Level WARN
        Set-NetIPAddress -InterfaceIndex $idx -IPAddress $localIp -SkipAsSource $false -ErrorAction SilentlyContinue
    }
    $binding = Get-NetAdapterBinding -Name $Adapter.Name -ComponentID 'ms_tcpip' -ErrorAction SilentlyContinue
    if ($binding -and -not $binding.Enabled) {
        Write-Log 'IPv4 绑定被关掉了。正在打开。' -Level WARN
        Enable-NetAdapterBinding -Name $Adapter.Name -ComponentID 'ms_tcpip' -ErrorAction SilentlyContinue
    }

    if (-not (Test-SameSubnet -Ip $localIp -PrefixLength $prefixLen -Other $Gateway)) {
        Write-Log '网关不在本机网段里，DHCP 给的掩码或网关不一致。重新获取地址。' -Level WARN
        Repair-Dhcp -Alias $Adapter.Name -InterfaceIndex $idx
        $fresh = Get-ConnectedWifi
        if ($fresh) {
            $Adapter = $fresh
            $idx = $Adapter.ifIndex
            $addr = @(Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -and $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' })
            if ($addr.Count -gt 0) {
                $localIp = [string]$addr[0].IPAddress
                $prefixLen = [int]$addr[0].PrefixLength
                $gwNow = Get-WifiGateway -InterfaceIndex $idx
                if ($gwNow) { $Gateway = $gwNow }
                Write-Log ("重新获取后: {0}/{1}，网关 {2}" -f $localIp, $prefixLen, $Gateway)
            }
        }
    }

    if (Test-SameSubnet -Ip $localIp -PrefixLength $prefixLen -Other $Gateway) {
        $network = Get-NetworkPrefixText -Ip $localIp -PrefixLength $prefixLen
        $onLink = @(Get-NetRoute -InterfaceIndex $idx -DestinationPrefix $network -AddressFamily IPv4 -ErrorAction SilentlyContinue)
        if ($onLink.Count -eq 0) {
            Write-Log ("缺少本网段直连路由 {0}。正在补上。" -f $network) -Level WARN
            $added = New-NetRoute -DestinationPrefix $network -InterfaceIndex $idx -NextHop '0.0.0.0' -RouteMetric 256 -ErrorAction SilentlyContinue
            if (-not $added) {
                & netsh.exe interface ipv4 add route prefix=$network interface="$($Adapter.Name)" metric=256 store=active | ForEach-Object { Write-Log $_ }
            }
        }
    } else {
        Write-Log '掩码仍然盖不住网关，跳过补直连路由。' -Level WARN
    }

    $hostRoute = @(Get-NetRoute -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object {
        $_.DestinationPrefix -eq ($Gateway + '/32') -and $_.NextHop -and $_.NextHop -ne '0.0.0.0'
    })
    foreach ($r in $hostRoute) {
        Write-Log ("删除把网关送出本网段的主机路由: {0} via {1}" -f $r.DestinationPrefix, $r.NextHop) -Level WARN
        Remove-NetRoute -InterfaceIndex $idx -DestinationPrefix $r.DestinationPrefix -NextHop $r.NextHop -Confirm:$false -ErrorAction SilentlyContinue
    }

    $foreign = @(Get-NetRoute -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object {
        $_.InterfaceIndex -ne $idx -and $_.DestinationPrefix -and $_.DestinationPrefix -match '/'
    })
    foreach ($r in $foreign) {
        $parts = [string]$r.DestinationPrefix -split '/'
        if ($parts.Count -ne 2) { continue }
        $isDefault = ($parts[0] -eq '0.0.0.0' -and $parts[1] -eq '0')
        $prefixBits = 0
        [void][int]::TryParse($parts[1], [ref]$prefixBits)
        $coversGw = (-not $isDefault) -and ($prefixBits -gt 0) -and (Test-SameSubnet -Ip $parts[0] -PrefixLength $prefixBits -Other $Gateway)
        if (-not $isDefault -and -not $coversGw) { continue }
        $owner = Get-NetAdapter -InterfaceIndex $r.InterfaceIndex -ErrorAction SilentlyContinue
        $virtual = $false
        if ($owner) {
            $virtual = ([string]$owner.InterfaceDescription -match 'WireGuard|Wintun|TAP|VPN|Clash|ZeroTier|Hamachi|sing-box|Meta|VMware|Virtual|Hyper-V|Lets|隧道') -or ([string]$owner.Name -match 'windows\d|WireGuard|Lets|Clash|Wintun|TAP|VPN|local$')
        }
        $down = $owner -and ($owner.Status -ne 'Up')
        if ($isDefault -and -not $virtual -and -not $down) {
            Write-Log ("保留另一块物理网卡的默认路由: {0} via {1}" -f $r.InterfaceAlias, $r.NextHop)
            continue
        }
        Write-Log ("删除抢占流量的路由: {0} via {1} on {2}" -f $r.DestinationPrefix, $r.NextHop, $r.InterfaceAlias) -Level WARN
        Remove-NetRoute -InterfaceIndex $r.InterfaceIndex -DestinationPrefix $r.DestinationPrefix -NextHop $r.NextHop -Confirm:$false -ErrorAction SilentlyContinue
        if ($virtual -and $owner.Status -eq 'Up') {
            Write-Log ("禁用虚拟网卡: {0}" -f $owner.Name) -Level WARN
            Disable-NetAdapter -Name $owner.Name -Confirm:$false -ErrorAction SilentlyContinue
        }
    }

    $haveDefault = @(Get-NetRoute -InterfaceIndex $idx -DestinationPrefix '0.0.0.0/0' -NextHop $Gateway -ErrorAction SilentlyContinue)
    if ($haveDefault.Count -eq 0) {
        Write-Log ("补上默认路由 0.0.0.0/0 -> {0}" -f $Gateway) -Level WARN
        New-NetRoute -DestinationPrefix '0.0.0.0/0' -InterfaceIndex $idx -NextHop $Gateway -RouteMetric 1 -ErrorAction SilentlyContinue | Out-Null
    }
    try {
        Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -WeakHostSend Enabled -WeakHostReceive Enabled -InterfaceMetric 10 -ErrorAction Stop
        Write-Log '已打开弱主机发送，并把这块网卡的跃点数设为 10。'
    } catch {
        Write-Log ("设置弱主机发送失败: {0}" -f $_.Exception.Message) -Level WARN
    }

    $keepBind = @('ms_tcpip', 'ms_tcpip6', 'ms_msclient', 'ms_server', 'ms_lltdio', 'ms_rspndr', 'ms_lldp', 'ms_pacer', 'ms_implat', 'ms_netbt')
    $binds = @(Get-NetAdapterBinding -Name $Adapter.Name -ErrorAction SilentlyContinue | Where-Object { $_.Enabled })
    foreach ($b in $binds) {
        $id = [string]$b.ComponentID
        $title = [string]$b.DisplayName
        Write-Log ("绑定: {0} / {1}" -f $id, $title)
        if ($keepBind -notcontains $id) {
            Write-Log ("卸下无线网卡上的额外绑定: {0} / {1}" -f $id, $title) -Level WARN
            Disable-NetAdapterBinding -Name $Adapter.Name -ComponentID $id -ErrorAction SilentlyContinue
        }
    }
    Write-Log '--- 网桥 ---'
    & netsh.exe bridge show adapter | ForEach-Object { Write-Log $_ }
    & netsh.exe bridge remove adapter "name=$($Adapter.Name)" | ForEach-Object { Write-Log $_ }
    $others = @(Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.ifIndex -ne $idx -and $_.Status -eq 'Up' })
    foreach ($a in $others) {
        $desc = [string]$a.InterfaceDescription
        $name = [string]$a.Name
        $virtual = ($desc -match 'WireGuard|Wintun|TAP|VPN|Clash|ZeroTier|Hamachi|VMware|VirtualBox|Hyper-V|Lets|隧道|Virtual') -or ($name -match 'windows\d|WireGuard|Lets|Clash|Wintun|TAP|VPN|local$')
        if (-not $virtual) { continue }
        Write-Log ("禁用仍在运行的虚拟网卡: {0} / {1}" -f $name, $desc) -Level WARN
        Disable-NetAdapter -Name $name -Confirm:$false -ErrorAction SilentlyContinue
    }

    foreach ($name in @('BFE', 'mpssvc', 'nsi', 'Dhcp', 'iphlpsvc', 'WlanSvc', 'netprofm')) {
        $svc = Get-Service -Name $name -ErrorAction SilentlyContinue
        if ($svc -and $svc.Status -ne 'Running') {
            Write-Log ("服务 {0} 没有运行。正在启动。" -f $name) -Level WARN
            try { Start-Service -Name $name -ErrorAction Stop } catch {
                Write-Log ("启动 {0} 失败: {1}" -f $name, $_.Exception.Message) -Level WARN
            }
        }
    }
    & netsh.exe interface ip delete destinationcache | ForEach-Object { Write-Log $_ }
    & netsh.exe interface ip delete arpcache | ForEach-Object { Write-Log $_ }
    $nic = Get-NetAdapter -Name $Adapter.Name -ErrorAction SilentlyContinue
    if ($nic) {
        try {
            Disable-NetAdapterChecksumOffload -InterfaceDescription $nic.InterfaceDescription -TcpIPv4 -UdpIPv4 -IpIPv4 -ErrorAction Stop
            Write-Log '已关闭这块无线网卡的 IPv4 校验和卸载。' -Level WARN
        } catch {
            Write-Log ("关闭校验和卸载失败: {0}" -f $_.Exception.Message) -Level WARN
        }
    }
    Write-Log '--- 当前 IPv4 路由 ---'
    & netsh.exe interface ipv4 show route | ForEach-Object { Write-Log $_ }
    if ($Adapter.PnPDeviceID) {
        Write-Log ("重新加载无线设备，让卸下的桥接和过滤驱动生效: {0}" -f $Adapter.InterfaceDescription) -Level WARN
        Disable-PnpDevice -InstanceId $Adapter.PnPDeviceID -Confirm:$false -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 3
        Enable-PnpDevice -InstanceId $Adapter.PnPDeviceID -Confirm:$false -ErrorAction SilentlyContinue
    } else {
        Write-Log '重启无线网卡，让新的绑定生效。'
        Restart-NetAdapter -Name $Adapter.Name -Confirm:$false -ErrorAction SilentlyContinue
    }
    $deadline = (Get-Date).AddSeconds(25)
    do {
        Start-Sleep -Seconds 2
        $back = Get-ConnectedWifi
    } while (-not $back -and (Get-Date) -lt $deadline)
    if ($back) { Write-Log ("无线已重新连上: {0}" -f $back.Name) } else { Write-Log '无线设备重新加载后还没有连上。' -Level WARN }
}

function Repair-GatewayPath {
    param($Adapter)
    Write-Log '网关 ping 超时或不可达。先清除本网卡的邻居缓存并重连无线。' -Level WARN
    Get-NetNeighbor -InterfaceIndex $Adapter.ifIndex -ErrorAction SilentlyContinue |
        Remove-NetNeighbor -Confirm:$false -ErrorAction SilentlyContinue
    $ssid = ''
    $wlan = & netsh.exe wlan show interfaces | Out-String
    if ($wlan -match '(?m)^\s*SSID\s*:\s*(.+)$') { $ssid = $Matches[1].Trim() }
    if ($ssid -and $ssid -ne '') {
        Write-Log ("断开并重连 SSID: {0}" -f $ssid)
        & netsh.exe wlan disconnect | Out-Null
        Start-Sleep -Seconds 2
        & netsh.exe wlan connect name="$ssid" | ForEach-Object { Write-Log $_ }
        Start-Sleep -Seconds 4
    }
    Write-Log ("重启网卡: {0}" -f $Adapter.Name)
    Restart-NetAdapter -Name $Adapter.Name -Confirm:$false -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 5
}

function Repair-DeadDefaultRoute {
    param([int]$WifiIndex)
    $routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.NextHop -and $_.NextHop -ne '0.0.0.0' })
    $wifiRoute = @($routes | Where-Object { $_.InterfaceIndex -eq $WifiIndex })
    $other = @($routes | Where-Object { $_.InterfaceIndex -ne $WifiIndex })
    if ($other.Count -eq 0) { return $false }
    Write-Log '存在不走当前 Wi-Fi 的默认路由。公网不通时，这会把流量送进已经断开的 VPN 或另一块网卡。' -Level WARN
    foreach ($r in $other) {
        $alias = [string]$r.InterfaceAlias
        Write-Log ("其它默认路由: {0} via {1} metric={2}" -f $alias, $r.NextHop, $r.RouteMetric)
    }
    try {
        Set-NetIPInterface -InterfaceIndex $WifiIndex -AddressFamily IPv4 -InterfaceMetric 10 -ErrorAction Stop
        Write-Log '已把 Wi-Fi 的接口跃点数设为 10，让它优先于其它默认路由。'
    } catch {
        Write-Log ("设置 Wi-Fi 跃点数失败: {0}" -f $_.Exception.Message) -Level WARN
    }
    foreach ($r in $other) {
        try {
            Set-NetIPInterface -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -InterfaceMetric 80 -ErrorAction SilentlyContinue
        } catch { }
        $hopOk = Test-PingHost -Target ([string]$r.NextHop) -Count 1
        if (-not $hopOk) {
            Write-Log ("下一跳 {0} 不通，删除这条默认路由。" -f $r.NextHop) -Level WARN
            Remove-NetRoute -InterfaceIndex $r.InterfaceIndex -DestinationPrefix '0.0.0.0/0' -Confirm:$false -ErrorAction SilentlyContinue
        }
    }
    $wg = @(Get-Service -Name 'WireGuardTunnel$*' -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Running' })
    $wgExe = Join-Path $env:ProgramFiles 'WireGuard\wireguard.exe'
    foreach ($svc in $wg) {
        $name = $svc.Name -replace '^WireGuardTunnel\$', ''
        if (Test-Path -LiteralPath $wgExe) {
            Write-Log ("断开没有带走公网流量的 WireGuard 隧道: {0}" -f $name) -Level WARN
            & $wgExe /uninstalltunnelservice $name | ForEach-Object { Write-Log $_ }
        }
    }
    return $true
}

function Repair-Dns {
    param([int]$InterfaceIndex, [string]$Alias)
    $old = @(Get-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty ServerAddresses)
    Write-Log ("当前 DNS: {0}" -f ($(if ($old.Count) { $old -join ', ' } else { '（空）' })))
    Write-Log '域名解析失败。把这块网卡的 DNS 改为 223.5.5.5 和 119.29.29.29。' -Level WARN
    $setOk = $false
    try {
        Set-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -ServerAddresses @('223.5.5.5', '119.29.29.29') -ErrorAction Stop
        $setOk = $true
    } catch {
        Write-Log ("按接口号设置 DNS 失败: {0}" -f $_.Exception.Message) -Level WARN
    }
    if (-not $setOk -and $Alias) {
        & netsh.exe interface ipv4 set dnsservers name="$Alias" static 223.5.5.5 primary validate=no | ForEach-Object { Write-Log $_ }
        & netsh.exe interface ipv4 add dnsservers name="$Alias" 119.29.29.29 index=2 validate=no | ForEach-Object { Write-Log $_ }
    }
    Clear-DnsClientCache -ErrorAction SilentlyContinue
    & ipconfig.exe /flushdns | ForEach-Object { Write-Log $_ }
}

function Repair-Proxy {
    $changed = $false
    $regPath = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
    $reg = Get-ItemProperty -Path $regPath -ErrorAction SilentlyContinue
    $enabled = $false
    if ($reg -and $null -ne $reg.ProxyEnable) { $enabled = ([int]$reg.ProxyEnable -eq 1) }
    $server = ''
    if ($reg -and $reg.ProxyServer) { $server = [string]$reg.ProxyServer }
    if ($enabled) {
        Write-Log ("系统代理已打开: {0}。网页打不开时先关掉它。" -f $server) -Level WARN
        Set-ItemProperty -Path $regPath -Name ProxyEnable -Value 0
        $changed = $true
    }
    $winhttp = & netsh.exe winhttp show proxy | Out-String
    Write-Log $winhttp.Trim()
    if ($winhttp -notmatch 'Direct access|直接访问') {
        Write-Log 'WinHTTP 代理不是直连。正在重置。' -Level WARN
        & netsh.exe winhttp reset proxy | ForEach-Object { Write-Log $_ }
        $changed = $true
    }
    return $changed
}

function Repair-HostsNcsi {
    $hostsPath = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
    if (-not (Test-Path -LiteralPath $hostsPath)) { return $false }
    $lines = @(Get-Content -LiteralPath $hostsPath -ErrorAction SilentlyContinue)
    $bad = @($lines | Where-Object { $_ -match 'msftconnecttest|msftncsi' -and $_ -notmatch '^\s*#' })
    if ($bad.Count -eq 0) { return $false }
    $bak = '{0}.bak-{1}' -f $hostsPath, (Get-Date -Format 'yyyyMMddHHmmss')
    Copy-Item -LiteralPath $hostsPath -Destination $bak -Force
    Write-Log ("Hosts 里有联网检测域名，已备份到 {0}，并注释这些行。" -f $bak) -Level WARN
    $new = foreach ($line in $lines) {
        if ($line -match 'msftconnecttest|msftncsi' -and $line -notmatch '^\s*#') { '# ' + $line } else { $line }
    }
    Set-Content -LiteralPath $hostsPath -Value $new -Encoding ASCII
    return $true
}

function Repair-IPv6Blackhole {
    param($Adapter)
    Write-Log 'IPv4 可以访问，IPv6 默认路由存在但 IPv6 不通。浏览器会先等 IPv6，于是网页打不开。只在这块无线网卡上关闭 IPv6。' -Level WARN
    Disable-NetAdapterBinding -Name $Adapter.Name -ComponentID 'ms_tcpip6' -ErrorAction SilentlyContinue
}

function Repair-Ncsi {
    Write-Log '正在恢复 Windows 联网检测。' -Level WARN
    $key = 'HKLM:\SYSTEM\CurrentControlSet\Services\NlaSvc\Parameters\Internet'
    if (Test-Path -LiteralPath $key) {
        $cur = Get-ItemProperty -Path $key -Name EnableActiveProbing -ErrorAction SilentlyContinue
        $val = 1
        if ($cur -and $null -ne $cur.EnableActiveProbing) { $val = [int]$cur.EnableActiveProbing }
        if ($val -ne 1) {
            Set-ItemProperty -Path $key -Name EnableActiveProbing -Value 1
            Write-Log '已把 EnableActiveProbing 设回 1。'
        }
    }
    foreach ($name in @('Dnscache', 'nsi', 'netprofm', 'NlaSvc')) {
        try {
            Restart-Service -Name $name -Force -ErrorAction Stop
            Write-Log ("已重启服务 {0}" -f $name)
        } catch {
            Write-Log ("重启 {0} 失败: {1}" -f $name, $_.Exception.Message) -Level WARN
        }
    }
}

function Test-NameResolves {
    param([Parameter(Mandatory = $true)][string]$Name)
    try {
        $ans = @(Resolve-DnsName -Name $Name -Type A -ErrorAction Stop | Where-Object { $_.IPAddress })
        if ($ans.Count -eq 0) { return $false }
        Write-Log ("{0} -> {1}" -f $Name, (($ans | Select-Object -ExpandProperty IPAddress) -join ', '))
        return $true
    } catch {
        Write-Log ("解析 {0} 失败: {1}" -f $Name, $_.Exception.Message) -Level WARN
        return $false
    }
}

function Test-WebUrl {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [string]$Expect = ''
    )
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 10 -MaximumRedirection 3
        $text = ''
        if ($resp.Content) { $text = ([string]$resp.Content).Trim() }
        Write-Log ("{0} -> HTTP {1} {2}" -f $Url, [int]$resp.StatusCode, $text.Substring(0, [Math]::Min(80, $text.Length)))
        if ($Expect -and $text -notlike ('*{0}*' -f $Expect)) { return $false }
        return ([int]$resp.StatusCode -ge 200 -and [int]$resp.StatusCode -lt 400)
    } catch {
        Write-Log ("打开 {0} 失败: {1}" -f $Url, $_.Exception.Message) -Level WARN
        return $false
    }
}

function Show-Summary {
    Write-Log '========== 诊断结果 =========='
    foreach ($s in $script:Steps) {
        $level = 'INFO'
        if ($s.Result -eq '失败') { $level = 'ERROR' }
        elseif ($s.Result -eq '已修复') { $level = 'OK' }
        Write-Log ("{0}: {1}。{2}" -f $s.Name, $s.Result, $s.Detail) -Level $level
    }
    if ($script:NeedReboot) {
        Write-Log '协议栈已经重置，必须重启电脑后才会生效。' -Level WARN
    }
    Write-Log ("日志: {0}" -f $LogFile)
}

if (-not (Test-IsAdministrator)) {
    Write-Host '需要管理员权限才能修改网卡、DNS 和代理。正在请求 UAC...' -ForegroundColor Yellow
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList @(
        '-NoExit', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath
    )
    exit 0
}

Write-Log '========== 开始诊断：Wi-Fi 已连接但无 Internet =========='
Write-Log '顺序：回环 -> 无线网卡 -> 本机地址 -> 网关 -> 公网 -> DNS -> 代理/Hosts -> 网页和联网检测'

# 1. 回环
Write-Log '----- 1. 本机回环 127.0.0.1 -----'
$loopOk = Test-PingHost -Target '127.0.0.1'
if (-not $loopOk) {
    Repair-TcpStack
    $loopOk = Test-PingHost -Target '127.0.0.1'
    if ($loopOk) {
        Add-Step '回环' '已修复' 'TCP/IP 栈已重置。请重启后再上网。'
    } else {
        Add-Step '回环' '失败' '127.0.0.1 仍然不通。协议栈重置后必须重启；重启后如果还不通，需要修复系统网络组件。'
        Show-Summary
        exit 1
    }
} else {
    Add-Step '回环' '通过' '本机 TCP/IP 协议栈能回答 127.0.0.1。'
}

# 2. 无线网卡
Write-Log '----- 2. 无线网卡 -----'
$allWifi = @(Get-WifiAdapters)
if ($allWifi.Count -eq 0) {
    Add-Step '无线网卡' '失败' '没有找到无线网卡。'
    Show-Summary
    exit 1
}
$disabled = @($allWifi | Where-Object { $_.Status -eq 'Disabled' })
foreach ($d in $disabled) {
    Write-Log ("启用已禁用的无线网卡: {0}" -f $d.Name) -Level WARN
    Enable-NetAdapter -Name $d.Name -Confirm:$false -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 3
$script:Wifi = Get-ConnectedWifi
if (-not $script:Wifi) {
    Write-Log '无线网卡没有处于已连接状态。正在查看 WLAN 接口。' -Level WARN
    & netsh.exe wlan show interfaces | ForEach-Object { Write-Log $_ }
    Add-Step '无线网卡' '失败' '网卡存在，但没有连上任何 Wi-Fi。请先在系统里连接那个可用的 Wi-Fi，然后重新运行本脚本。'
    Show-Summary
    exit 1
}
Write-Log ("使用无线网卡: {0} (ifIndex={1})" -f $script:Wifi.Name, $script:Wifi.ifIndex)
& netsh.exe wlan show interfaces | ForEach-Object { Write-Log $_ }
Add-Step '无线网卡' '通过' ("已连接，网卡名 {0}。" -f $script:Wifi.Name)

# 3. 本机地址
Write-Log '----- 3. 本机 IPv4 地址 -----'
$ip = Get-WifiIPv4 -InterfaceIndex $script:Wifi.ifIndex
Write-Log ("当前 IPv4: {0}" -f ($(if ($ip) { $ip } else { '（没有）' })))
$ipBad = (-not $ip) -or ($ip -like '169.254.*')
if ($ipBad) {
    Repair-Dhcp -Alias $script:Wifi.Name -InterfaceIndex $script:Wifi.ifIndex
    $script:Wifi = Get-ConnectedWifi
    if (-not $script:Wifi) {
        Add-Step '本机地址' '失败' '重新获取地址后无线网卡掉线了。'
        Show-Summary
        exit 1
    }
    $ip = Get-WifiIPv4 -InterfaceIndex $script:Wifi.ifIndex
    if ((-not $ip) -or ($ip -like '169.254.*')) {
        Add-Step '本机地址' '失败' 'DHCP 没有发来地址。请确认路由器的 DHCP 已打开，或手机热点允许新设备。'
        Show-Summary
        exit 1
    }
    Add-Step '本机地址' '已修复' ("重新获得 {0}。" -f $ip)
} else {
    Add-Step '本机地址' '通过' ("地址 {0}。" -f $ip)
}

# 4. 网关
Write-Log '----- 4. 默认网关 -----'
$gw = Get-WifiGateway -InterfaceIndex $script:Wifi.ifIndex
if (-not $gw) {
    Write-Log '没有默认网关。再向 DHCP 要一次。' -Level WARN
    Repair-Dhcp -Alias $script:Wifi.Name -InterfaceIndex $script:Wifi.ifIndex
    $script:Wifi = Get-ConnectedWifi
    if ($script:Wifi) { $gw = Get-WifiGateway -InterfaceIndex $script:Wifi.ifIndex }
}
$gwOk = $false
$gwKind = 'missing'
if (-not $gw) {
    Add-Step '网关' '失败' 'DHCP 没有提供网关。继续检查公网、DNS 和代理。'
} else {
    Write-Log ("网关: {0}" -f $gw)
    $gwResult = Invoke-PingDetail -Target $gw
    $gwOk = $gwResult.Ok
    $gwKind = $gwResult.Kind
    $gwRepaired = $false
    if (-not $gwOk -and $gwKind -eq 'general') {
        Repair-LocalSendPath -Adapter $script:Wifi -Gateway $gw
        $gwRepaired = $true
        $script:Wifi = Get-ConnectedWifi
        if ($script:Wifi) {
            $gw = Get-WifiGateway -InterfaceIndex $script:Wifi.ifIndex
            if ($gw) {
                $gwResult = Invoke-PingDetail -Target $gw
                $gwOk = $gwResult.Ok
                $gwKind = $gwResult.Kind
            }
        }
    }
    if (-not $gwOk -and $gwKind -ne 'general' -and $script:Wifi) {
        Repair-GatewayPath -Adapter $script:Wifi
        $gwRepaired = $true
        $script:Wifi = Get-ConnectedWifi
        if ($script:Wifi) {
            $gw = Get-WifiGateway -InterfaceIndex $script:Wifi.ifIndex
            if ($gw) {
                $gwResult = Invoke-PingDetail -Target $gw
                $gwOk = $gwResult.Ok
                $gwKind = $gwResult.Kind
            }
        }
    }
    if ($gwOk) {
        Add-Step '网关' $(if ($gwRepaired) { '已修复' } else { '通过' }) ("可以 ping 通 {0}。" -f $gw)
    } elseif ($gwKind -eq 'general') {
        Add-Step '网关' '失败' ("ping {0} 仍是一般故障：本机拒绝把包从网卡发出去。已核对掩码、直连路由、虚拟网卡和过滤绑定。脚本继续检查公网和网页。" -f $gw)
    } else {
        Add-Step '网关' '失败' ("ping {0} 仍然失败（{1}）。脚本继续检查公网、DNS 和网页。" -f $gw, $gwKind)
    }
}

# 5. 公网
Write-Log '----- 5. 公网（先 ICMP，ICMP 被禁再试 TCP 443） -----'
$publicTargets = @(
    @{ Name = 'AliDNS'; Ip = '223.5.5.5' },
    @{ Name = '114DNS'; Ip = '114.114.114.114' },
    @{ Name = 'DNSPod'; Ip = '119.29.29.29' }
)
function Test-PublicReachable {
    foreach ($t in $publicTargets) {
        if (Test-PingHost -Target $t.Ip -Count 1) {
            Write-Log ("公网 ICMP 通: {0} {1}" -f $t.Name, $t.Ip) -Level OK
            return $true
        }
    }
    Write-Log '公网 ICMP 都不通。有的网络会禁 ping，改测 TCP 443。' -Level WARN
    foreach ($t in $publicTargets) {
        if (Test-TcpPort -Ip $t.Ip -Port 443) {
            Write-Log ("公网 TCP 443 通: {0} {1}" -f $t.Name, $t.Ip) -Level OK
            return $true
        }
        Write-Log ("TCP 443 不通: {0} {1}" -f $t.Name, $t.Ip) -Level WARN
    }
    return $false
}
$fixedRoute = $false
$publicOk = $false
if ($script:Wifi) {
    $publicOk = Test-PublicReachable
    if (-not $publicOk) {
        $fixedRoute = Repair-DeadDefaultRoute -WifiIndex $script:Wifi.ifIndex
        if ($fixedRoute) {
            Start-Sleep -Seconds 2
            $publicOk = Test-PublicReachable
            if (-not $gwOk -and $gw) {
                Write-Log '拆除错误默认路由后再测网关。'
                $again = Invoke-PingDetail -Target $gw
                if ($again.Ok) {
                    $gwOk = $true
                    $gwKind = 'ok'
                    $step = @($script:Steps | Where-Object { $_.Name -eq '网关' } | Select-Object -Last 1)
                    if ($step.Count -gt 0) {
                        $step[0].Result = '已修复'
                        $step[0].Detail = ("拆除抢占的默认路由后，可以 ping 通 {0}。" -f $gw)
                    }
                }
            }
        }
    }
}
if (-not $publicOk) {
    if ($gwOk) {
        Add-Step '公网' '失败' '网关能 ping 通，但公网 IP 的 ping 和 443 都不通。继续检查 DNS、代理和网页。'
    } else {
        Add-Step '公网' '失败' '公网 IP 的 ping 和 443 都不通。继续检查 DNS、代理和网页。'
    }
} elseif ($fixedRoute) {
    Add-Step '公网' '已修复' '已调整默认路由，可以到达公网 IP。'
} else {
    Add-Step '公网' '通过' '可以到达公网 IP。若之前只有网页不行，问题在 DNS、代理或 IPv6。'
}

if (-not $script:Wifi) {
    Add-Step '后续检查' '失败' '修复过程中无线网卡断开了，DNS、代理和网页没有继续。'
    Show-Summary
    exit 1
}

# 6. DNS
Write-Log '----- 6. DNS -----'
$dnsNames = @('www.baidu.com', 'www.qq.com', 'www.msftconnecttest.com')
$dnsOk = $true
if ($gwOk -or $gwKind -ne 'general') {
    foreach ($n in $dnsNames) {
        if (-not (Test-NameResolves -Name $n)) { $dnsOk = $false }
    }
} else {
    $dnsOk = $false
}
if (-not $gwOk -and $gwKind -eq 'general') {
    Repair-Dns -InterfaceIndex $script:Wifi.ifIndex -Alias $script:Wifi.Name
    Add-Step 'DNS' '失败' '网关仍是一般故障，数据包发不出去，域名也无法查询。已把 DNS 写成 223.5.5.5 和 119.29.29.29。'
    $dnsOk = $false
} elseif (-not $dnsOk) {
    Repair-Dns -InterfaceIndex $script:Wifi.ifIndex -Alias $script:Wifi.Name
    $dnsOk = $true
    foreach ($n in $dnsNames) {
        if (-not (Test-NameResolves -Name $n)) { $dnsOk = $false }
    }
    if ($dnsOk) {
        Add-Step 'DNS' '已修复' '已改用 223.5.5.5 和 119.29.29.29，域名可以解析。'
    } else {
        Add-Step 'DNS' '失败' '更换公共 DNS 后仍然无法解析。脚本继续检查代理和网页。'
    }
} else {
    Add-Step 'DNS' '通过' 'www.baidu.com、www.qq.com、www.msftconnecttest.com 都能解析。'
}

# 7. 代理和 Hosts
Write-Log '----- 7. 代理与 Hosts -----'
$proxyChanged = Repair-Proxy
$hostsChanged = Repair-HostsNcsi
if ($proxyChanged -or $hostsChanged) {
    Add-Step '代理/Hosts' '已修复' '已关闭拦截网页的系统代理或 WinHTTP 代理，或注释了 Hosts 里的联网检测域名。'
} else {
    Add-Step '代理/Hosts' '通过' '没有启用系统代理，Hosts 里也没有联网检测域名。'
}

# 8. 网页
Write-Log '----- 8. 网页 -----'
$webOk = Test-WebUrl -Url 'https://www.baidu.com'
if (-not $webOk) {
    $v6Route = @(Get-NetRoute -AddressFamily IPv6 -DestinationPrefix '::/0' -InterfaceIndex $script:Wifi.ifIndex -ErrorAction SilentlyContinue)
    $v4 = $null
    try {
        $a = @(Resolve-DnsName -Name 'www.baidu.com' -Type A -ErrorAction Stop | Where-Object { $_.IPAddress })
        if ($a.Count -gt 0) { $v4 = [string]$a[0].IPAddress }
    } catch { }
    $v4Http = $false
    if ($v4) { $v4Http = Test-WebUrl -Url ("https://{0}" -f $v4) }
    $v6Bad = $false
    if ($v6Route.Count -gt 0) {
        $v6Bad = -not (Test-TcpPort -Ip '2400:3200::1' -Port 443 -TimeoutMs 3000)
    }
    if ($v4Http -and $v6Bad) {
        Repair-IPv6Blackhole -Adapter $script:Wifi
        $webOk = Test-WebUrl -Url 'https://www.baidu.com'
        if ($webOk) {
            Add-Step '网页' '已修复' 'IPv4 正常、IPv6 黑洞。已在这块无线网卡上关闭 IPv6，百度可以打开。'
        }
    }
}
if (-not $webOk) {
    if ($dnsOk -and $publicOk) {
        Add-Step '网页' '失败' '公网和 DNS 都正常，但 HTTPS 网页仍打不开。若这是需要登录的门户 Wi-Fi，请用浏览器打开任意网址完成认证。'
    } else {
        Add-Step '网页' '失败' 'https://www.baidu.com 打不开。上面标成失败的那一层就是当前断点。'
    }
} elseif (-not ($script:Steps | Where-Object { $_.Name -eq '网页' })) {
    Add-Step '网页' '通过' 'https://www.baidu.com 可以打开。'
}

# 9. Windows「无 Internet」图标
Write-Log '----- 9. Windows 联网检测 -----'
$ncsiOk = Test-WebUrl -Url 'http://www.msftconnecttest.com/connecttest.txt' -Expect 'Microsoft Connect Test'
if (-not $ncsiOk -and $gwOk) {
    Repair-Ncsi
    Start-Sleep -Seconds 3
    $ncsiOk = Test-WebUrl -Url 'http://www.msftconnecttest.com/connecttest.txt' -Expect 'Microsoft Connect Test'
}
if ($ncsiOk) {
    Add-Step '联网检测' '通过' '已收到 Microsoft Connect Test。任务栏不应再显示无 Internet。'
} else {
    Add-Step '联网检测' '失败' '网页可能已经能开，但微软的联网检测仍失败，任务栏会继续显示无 Internet。检测地址是 http://www.msftconnecttest.com/connecttest.txt 。'
}

Show-Summary
if ($script:NeedReboot) { exit 2 }
$failed = @($script:Steps | Where-Object { $_.Result -eq '失败' })
if ($failed.Count -gt 0) { exit 1 }
exit 0
