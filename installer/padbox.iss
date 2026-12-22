; Instalador do PadBox (Inno Setup 6). Compile pelo CONSTRUIR.bat ou abra no Inno Setup.
#define AppName "PadBox"
#ifndef AppVersion
#define AppVersion "1.0.0"
#endif
#define AppExe "PadBox.exe"
#define VBCableSetup "vbcable\VBCABLE_Setup_x64.exe"

[Setup]
AppId={{1B99A211-4367-4200-A518-69B6B1428BC7}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=PadBox-Setup-{#AppVersion}
SetupIconFile=..\assets\padbox2.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "docs\vbcable_en.txt"; InfoAfterFile: "docs\credits_en.txt"
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"; InfoBeforeFile: "docs\vbcable_pt.txt"; InfoAfterFile: "docs\credits_pt.txt"

[CustomMessages]
en.VBCableTask=VB-CABLE (virtual audio cable)
en.VBCableDesc=Get VB-CABLE, needed to send sounds to Discord, OBS and games (leave unchecked if you already have it)
ptbr.VBCableTask=VB-CABLE (cabo de áudio virtual)
ptbr.VBCableDesc=Instalar o VB-CABLE, necessário para mandar os sons para Discord, OBS e jogos (deixe desmarcado se você já tem)
en.RemoveData=Also delete your PadBox settings and sounds?
ptbr.RemoveData=Apagar também suas configurações e seus sons do PadBox?

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "vbcable"; Description: "{cm:VBCableDesc}"; GroupDescription: "{cm:VBCableTask}"; Flags: unchecked

[Files]
Source: "..\dist\PadBox\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion createallsubdirs
#if FileExists(SourcePath + VBCableSetup)
Source: "vbcable\*"; DestDir: "{tmp}\vbcable"; Flags: recursesubdirs deleteafterinstall; Tasks: vbcable
#endif

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
#if FileExists(SourcePath + VBCableSetup)
Filename: "{tmp}\{#VBCableSetup}"; Flags: waituntilterminated; Tasks: vbcable
#else
Filename: "https://vb-audio.com/Cable/"; Flags: shellexec; Tasks: vbcable
#endif
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
// Guarda o idioma escolhido no instalador para o PadBox abrir no mesmo idioma.
procedure CurStepChanged(CurStep: TSetupStep);
var
  L: String;
begin
  if CurStep = ssPostInstall then
  begin
    if ActiveLanguage = 'ptbr' then L := 'pt' else L := 'en';
    SaveStringToFile(ExpandConstant('{app}\language.txt'), L, False);
  end;
end;

// Ao desinstalar, pergunta se quer apagar também as configurações e sons.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if MsgBox(CustomMessage('RemoveData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\PadBox'), True, True, True);
end;
