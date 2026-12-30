# Окошко: передаёт ключи кухонной панели на телевизор. Сами ключи никуда больше не пишутся.
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$adb = Get-ChildItem "$env:LOCALAPPDATA\StationMiniRoot\tools" -Recurse -Filter adb.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
$tvMac = 'b4-ad-a3-23-2c-2f'

function Test-Tv($d) { return "$(& $adb -s $d shell pm path ru.kitchen.tv 2>$null)" -match 'package:' }
function Get-TvIps { return @(arp -a | Where-Object { $_ -match $tvMac } | ForEach-Object { ($_.Trim() -split '\s+')[0] } | Select-Object -Unique) }

# Работает и после перезапуска adb, и если у телевизора сменился адрес
function Find-Tv {
  # первая команда сама запускает adb, если он не работал
  $list = @(& $adb devices 2>$null | Where-Object { $_ -match '^(\S+)\s+device\s*$' } | ForEach-Object { ($_ -split '\s+')[0] })
  foreach ($d in $list) { if (Test-Tv $d) { return $d } }
  $ips = Get-TvIps
  if (-not $ips) {
    # компьютер давно не общался с телевизором: опрашиваем домашнюю сеть, чтобы узнать его адрес
    $nets = @([Net.Dns]::GetHostAddresses([Net.Dns]::GetHostName()) | Where-Object { "$_" -match '^192\.168\.' } | ForEach-Object { "$_" -replace '\.\d+$', '' } | Select-Object -Unique)
    foreach ($n in $nets) {
      $jobs = 1..254 | ForEach-Object { (New-Object Net.NetworkInformation.Ping).SendPingAsync("$n.$_", 700) }
      try { [void][Threading.Tasks.Task]::WaitAll($jobs, 4000) } catch { }
    }
    $ips = Get-TvIps
  }
  foreach ($ip in $ips) {
    & $adb disconnect "${ip}:5555" 2>$null | Out-Null   # убирает зависшее соединение именно с телевизором
    & $adb connect "${ip}:5555" 2>$null | Out-Null
    for ($i = 0; $i -lt 4; $i++) { if (Test-Tv "${ip}:5555") { return "${ip}:5555" }; Start-Sleep -Milliseconds 700 }
  }
  return $null
}

$f = New-Object Windows.Forms.Form -Property @{ Text = 'Ключи для кухонной панели на телевизоре'; ClientSize = '520,330'; StartPosition = 'CenterScreen'; Font = 'Segoe UI,10'; FormBorderStyle = 'FixedDialog'; MaximizeBox = $false }
$y = 12; $box = @{}
foreach ($r in @(
    @('sync_token', 'Ключ синхронизации (тот же, что в окне «СИНХР» на iPad):', $true),
    @('igor_host', 'Адрес сервера Игоря:', $false),
    @('igor_key', 'Код Игоря для экрана:', $true))) {
  $f.Controls.Add((New-Object Windows.Forms.Label -Property @{ Text = $r[1]; Location = "15,$y"; Size = '490,22' }))
  $t = New-Object Windows.Forms.TextBox -Property @{ Location = "15,$($y + 24)"; Size = '490,26'; UseSystemPasswordChar = $r[2] }
  $f.Controls.Add($t); $box[$r[0]] = $t; $y += 66
}
$msg = New-Object Windows.Forms.Label -Property @{ Text = 'Можно заполнить не всё. Телевизор должен быть включён.'; Location = "15,$y"; Size = '490,48' }
$ok = New-Object Windows.Forms.Button -Property @{ Text = 'Передать на телевизор'; Location = "15,$($y + 55)"; Size = '220,36' }
$f.Controls.Add($msg); $f.Controls.Add($ok); $f.AcceptButton = $ok
$ok.Add_Click({
  $extra = @()
  foreach ($k in $box.Keys) {
    $v = $box[$k].Text.Trim(); if (-not $v) { continue }
    if ($v -notmatch '^[A-Za-z0-9_.:/+=\-]+$') { $msg.Text = 'В одном из полей лишние символы или пробелы, проверь его.'; return }
    $extra += "--es $k '$v'"
  }
  if (-not $extra) { $msg.Text = 'Впиши хотя бы одно поле.'; return }
  $msg.Text = 'Ищу телевизор, это может занять до 20 секунд…'; $f.Refresh()
  if (-not $adb) { $msg.Text = 'Не нашла программу adb. Напиши об этом Claude.'; return }
  $tv = Find-Tv
  if (-not $tv) { $msg.Text = 'Телевизор не отвечает. Включи его и нажми ещё раз.'; return }
  # первый запуск нужен, чтобы Android разрешил приложению принять ключи
  & $adb -s $tv shell am start -n ru.kitchen.tv/.MainActivity | Out-Null
  Start-Sleep 3
  $out = "$(& $adb -s $tv shell "am broadcast -n ru.kitchen.tv/.SetupReceiver $($extra -join ' ')")"
  if ($out -notmatch 'data="ok"') { $msg.Text = 'Телевизор не принял ключи. Напиши об этом Claude.'; return }
  & $adb -s $tv shell input keyevent 3 | Out-Null
  Start-Sleep 2
  & $adb -s $tv shell am start -n ru.kitchen.tv/.MainActivity | Out-Null
  foreach ($k in @($box.Keys)) { $box[$k].Text = '' }
  $msg.Text = 'Готово! Ключи на телевизоре, панель сейчас обновится.'
})
[void]$f.ShowDialog()
