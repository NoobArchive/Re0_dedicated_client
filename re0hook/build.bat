@echo off
REM Build armeabi-v7a libre0hook.so (NDK r30; see docs/native-toolchain.md)
setlocal
set NDK=D:\Android\Sdk\ndk\30.0.16248370
set CLANG=%NDK%\toolchains\llvm\prebuilt\windows-x86_64\bin\armv7a-linux-androideabi21-clang.cmd
set BIN=%NDK%\toolchains\llvm\prebuilt\windows-x86_64\bin

"%CLANG%" -shared -fPIC -O2 -Wall -Wextra -o libre0hook.so re0hook.c
if errorlevel 1 ( echo BUILD FAILED & exit /b 1 )

echo.
echo === readelf -h ^(expect Class=ELF32 / Machine=ARM^) ===
"%BIN%\llvm-readelf.exe" -h libre0hook.so | findstr /i "Class Machine Type"
echo === dynamic ^(expect DT_NEEDED libc.so and DT_INIT_ARRAY^) ===
"%BIN%\llvm-readelf.exe" -d libre0hook.so | findstr /i "NEEDED INIT"
echo.
echo output: %CD%\libre0hook.so
endlocal
