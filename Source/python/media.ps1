# Used by music.py when the faster Python packages are not installed. The request comes in environment variables, never as script text.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false
$action=$env:JARVIS_MEDIA
if($action -like 'volume*' -or $action -like '*mute'){
Add-Type -TypeDefinition @'
using System;using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume{int a();int b();int c();int d();
int SetMasterVolumeLevelScalar(float level,Guid context);int e();int GetMasterVolumeLevelScalar(out float level);int f();int g();int h();int i();
int SetMute([MarshalAs(UnmanagedType.Bool)]bool mute,Guid context);int GetMute([MarshalAs(UnmanagedType.Bool)]out bool mute);}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice{int Activate(ref Guid id,int context,int parameters,out IAudioEndpointVolume volume);}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator{int a();int GetDefaultAudioEndpoint(int flow,int role,out IMMDevice device);}
[ComImport,Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]class MMDeviceEnumerator{}
public class JarvisVolume{
static IAudioEndpointVolume Get(){var all=new MMDeviceEnumerator() as IMMDeviceEnumerator;IMMDevice d;Marshal.ThrowExceptionForHR(all.GetDefaultAudioEndpoint(0,1,out d));
Guid id=typeof(IAudioEndpointVolume).GUID;IAudioEndpointVolume v;Marshal.ThrowExceptionForHR(d.Activate(ref id,23,0,out v));return v;}
public static int Level{get{float n;Marshal.ThrowExceptionForHR(Get().GetMasterVolumeLevelScalar(out n));return (int)Math.Round(n*100);}
set{Marshal.ThrowExceptionForHR(Get().SetMasterVolumeLevelScalar(value/100f,Guid.Empty));}}
public static bool Mute{get{bool m;Marshal.ThrowExceptionForHR(Get().GetMute(out m));return m;}set{Marshal.ThrowExceptionForHR(Get().SetMute(value,Guid.Empty));}}}
'@
if($action -eq 'mute'){[JarvisVolume]::Mute=$true}
elseif($action -eq 'unmute'){[JarvisVolume]::Mute=$false}
elseif($env:JARVIS_LEVEL -match '^\d{1,3}$'){[JarvisVolume]::Level=[Math]::Min(100,[int]$env:JARVIS_LEVEL);if([int]$env:JARVIS_LEVEL -gt 0){[JarvisVolume]::Mute=$false}}
@{level=[JarvisVolume]::Level;muted=[JarvisVolume]::Mute}|ConvertTo-Json -Compress
exit
}
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$asTask=([System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Await($operation,$type){$task=$asTask.MakeGenericMethod($type).Invoke($null,@($operation));if(-not $task.Wait(4000)){throw 'Windows did not answer'};$task.Result}
$manager=Await ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
$session=$manager.GetCurrentSession()
if($null -eq $session){'{"session":false}';exit}
$done=$true
switch($action){
'play'{$done=Await ($session.TryPlayAsync()) ([bool])}
'pause'{$done=Await ($session.TryPauseAsync()) ([bool])}
'next'{$done=Await ($session.TrySkipNextAsync()) ([bool])}
'previous'{$done=Await ($session.TrySkipPreviousAsync()) ([bool])}
}
$track=Await ($session.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
@{session=$true;done=$done;title=$track.Title;artist=$track.Artist;app=$session.SourceAppUserModelId;playing=($session.GetPlaybackInfo().PlaybackStatus -eq 'Playing')}|ConvertTo-Json -Compress
