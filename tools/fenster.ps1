# Verhindert, dass ein versehentlicher Klick in das Fenster das Skript anhaelt (QuickEdit). Gilt nur fuer dieses Fenster.
try {
  Add-Type -Namespace Poe2 -Name Konsole -MemberDefinition @"
[DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int n);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr h, out uint m);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr h, uint m);
"@
  $h = [Poe2.Konsole]::GetStdHandle(-10); $m = [uint32]0
  if ([Poe2.Konsole]::GetConsoleMode($h, [ref]$m)) { [void][Poe2.Konsole]::SetConsoleMode($h, ($m -band 0xFFBF) -bor 0x80) }
} catch { }
