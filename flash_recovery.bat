@echo off
rem ============================================================
rem  Luminara - flash du recovery OrangeFox (Pixel 9 Pro "caiman")
rem  Ce script :
rem    1. telecharge OrangeFox R11.3 RC5 pour zumapro (si absent)
rem    2. verifie son SHA256
rem    3. telecharge platform-tools (adb/fastboot) si besoin
rem    4. redemarre le telephone en mode bootloader
rem    5. flashe OrangeFox dans vendor_boot des DEUX slots (A/B)
rem    6. redemarre en recovery
rem  Apres quoi tu peux faire : adb sideload luminara-caiman-*.zip
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul

set "FOX_URL=https://github.com/leegarchat/twrp_device_google_pixels/releases/download/RC5/OrangeFox-R11.3_RC5-zumapro.img"
set "FOX_NAME=OrangeFox-R11.3_RC5-zumapro.img"
set "FOX_SHA256=2af836965bdd04c277a24e9dad742eb54424d1a05afbb2301fd8c231a7afa2bd"
set "PT_URL=https://dl.google.com/android/repository/platform-tools-latest-windows.zip"

cd /d "%~dp0"
echo.
echo  ============================================
echo   Luminara - installation du recovery
echo   Google Pixel 9 Pro ^(caiman^)
echo  ============================================
echo.

rem ------------------------------------------------------------
rem 1. fastboot/adb presents ?
rem ------------------------------------------------------------
set "FASTBOOT_CMD=fastboot"
set "ADB_CMD=adb"
where fastboot >nul 2>nul
if not errorlevel 1 goto :pt_ok
if exist "platform-tools\fastboot.exe" (
  set "FASTBOOT_CMD=%~dp0platform-tools\fastboot.exe"
  set "ADB_CMD=%~dp0platform-tools\adb.exe"
  echo [i] fastboot local trouve.
  goto :pt_ok
)
echo [i] fastboot/adb absents - telechargement de platform-tools...
call :download "%PT_URL%" "platform-tools.zip" || goto :fail_dl_pt
if exist "platform-tools" rmdir /s /q "platform-tools"
echo [i] Extraction...
powershell -NoProfile -Command "Expand-Archive -Path 'platform-tools.zip' -DestinationPath '.' -Force"
if not exist "platform-tools\fastboot.exe" goto :fail_pt
del /q platform-tools.zip >nul 2>nul
set "FASTBOOT_CMD=%~dp0platform-tools\fastboot.exe"
set "ADB_CMD=%~dp0platform-tools\adb.exe"
echo [OK] platform-tools prets.
:pt_ok

rem ------------------------------------------------------------
rem 2. OrangeFox present + SHA256 correct ?
rem ------------------------------------------------------------
if exist "%FOX_NAME%" (
  echo [i] Verification de %FOX_NAME% ...
  call :sha256 "%FOX_NAME%"
  if /i "%SHA256_GOT%"=="%FOX_SHA256%" (
    echo [OK] SHA256 correct.
    goto :fox_ok
  )
  echo [!] Fichier present mais SHA256 different - re-telechargement...
  del /q "%FOX_NAME%"
)
echo [i] Telechargement de OrangeFox RC5 zumapro ^(64 Mo^)...
call :download "%FOX_URL%" "%FOX_NAME%" || goto :fail_dl_fox
call :sha256 "%FOX_NAME%"
if /i not "%SHA256_GOT%"=="%FOX_SHA256%" goto :fail_sha
echo [OK] SHA256 verifie.
:fox_ok

rem ------------------------------------------------------------
rem 3. reboot bootloader
rem ------------------------------------------------------------
echo.
echo [i] Redemarrage en mode bootloader...
"%ADB_CMD%" devices >nul 2>nul
"%ADB_CMD%" reboot bootloader >nul 2>nul
if errorlevel 1 (
  echo [!] Pas de telephone en ADB.
  echo     Redemarre-le manuellement en bootloader :
  echo       - eteins le telephone
  echo       - appuie POWER + VOLUME BAS jusqu'au menu fastboot
)
call :wait_fastboot
if errorlevel 1 goto :fail_fb

rem ------------------------------------------------------------
rem 4. flash vendor_boot sur les 2 slots
rem ------------------------------------------------------------
echo.
echo [i] Flash de OrangeFox dans vendor_boot ^(slot A + slot B^)...
"%FASTBOOT_CMD%" flash --slot=all vendor_boot "%FOX_NAME%"
if not errorlevel 1 goto :flash_ok
echo [i] Nouvel essai sans --slot=all ...
"%FASTBOOT_CMD%" flash vendor_boot_a "%FOX_NAME%"
if errorlevel 1 goto :fail_flash
"%FASTBOOT_CMD%" flash vendor_boot_b "%FOX_NAME%"
if errorlevel 1 goto :fail_flash
:flash_ok
echo [OK] Recovery flashe sur les deux slots.

rem ------------------------------------------------------------
rem 5. reboot recovery
rem ------------------------------------------------------------
echo.
echo [i] Redemarrage en recovery...
"%FASTBOOT_CMD%" reboot recovery >nul 2>nul
if errorlevel 1 (
  echo [!] fastboot reboot recovery indisponible.
  echo     Fais : fastboot reboot, puis maintiens POWER + VOLUME HAUT
  echo     jusqu'a l'ecran de recovery.
)

echo.
echo  ============================================================
echo   RECOVERY INSTALLE
echo  ============================================================
echo.
echo  Ensuite, pour installer Luminara ^(Linux^) :
echo    1. Dans OrangeFox : Advanced - ADB Sideload - Swipe
echo    2. Sur le PC : adb sideload luminara-caiman-X.X.zip
echo    3. Redemarre le systeme depuis le recovery
echo.
pause
exit /b 0

rem ------------------------------------------------------------
:download
rem %1 = url, %2 = fichier destination
where curl >nul 2>nul
if not errorlevel 1 (
  echo [i] curl : %~1
  curl -L -# -o "%~2" "%~1"
  exit /b %errorlevel%
)
echo [i] PowerShell : %~1
powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -Uri '%~1' -OutFile '%~2' -UseBasicParsing"
exit /b %errorlevel%

:sha256
rem %1 = fichier, resultat dans SHA256_GOT
set "SHA256_GOT="
for /f "tokens=1" %%H in ('certutil -hashfile "%~1" SHA256 2^>nul ^| findstr /r "^[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]"') do if not defined SHA256_GOT set "SHA256_GOT=%%H"
goto :eof

:wait_fastboot
echo [i] Attente du telephone en fastboot ^(15 s max^)...
set /a WAITN=0
:wf_loop
"%FASTBOOT_CMD%" devices 2>nul | findstr /i "fastboot" >nul
if not errorlevel 1 (
  echo [OK] Telephone detecte en fastboot.
  exit /b 0
)
set /a WAITN+=1
if %WAITN% geq 15 (
  exit /b 1
)
timeout /t 1 /nobreak >nul
goto :wf_loop

rem ------------------------------------------------------------
:fail_dl_pt
echo [ERREUR] Impossible de telecharger platform-tools.
echo   Telecharge-les manuellement :
echo   https://developer.android.com/studio/releases/platform-tools
echo   puis decompresse le zip a cote de ce script ^(dossier platform-tools^).
goto :theend

:fail_pt
echo [ERREUR] L'extraction de platform-tools a echoue.
goto :theend

:fail_dl_fox
echo [ERREUR] Impossible de telecharger OrangeFox.
echo   Telecharge manuellement :
echo   %FOX_URL%
echo   et place le fichier %FOX_NAME% a cote de ce script.
goto :theend

:fail_sha
echo [ERREUR] SHA256 de OrangeFox invalide ^(fichier corrompu^).
echo   Attendu : %FOX_SHA256%
echo   Obtenu  : %SHA256_GOT%
goto :theend

:fail_fb
echo [ERREUR] Aucun telephone detecte en fastboot.
echo   Verifie le cable, les drivers USB Google ^(usbdriver^),
echo   et que le telephone est bien en mode bootloader.
goto :theend

:fail_flash
echo [ERREUR] Le flash de vendor_boot a echoue.
echo   Verifie que le bootloader est DEVERROUILLE ^(fastboot flashing unlock^).
goto :theend

:theend
echo.
pause
exit /b 1
