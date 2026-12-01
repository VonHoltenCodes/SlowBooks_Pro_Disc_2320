/* Stand-in for the real installer in the wine smoke test. It reports where it
   was started from (debug output, standard output, and a note in the test
   prefix's TEMP folder, since a program started through the shell does not
   inherit the test's standard output) and exits. */
#include <windows.h>

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR cmd, int show)
{
    (void)inst; (void)prev; (void)cmd; (void)show;
    wchar_t self[1024], cwd[1024], msg[2200];
    GetModuleFileNameW(NULL, self, 1024);
    GetCurrentDirectoryW(1024, cwd);
    wsprintfW(msg, L"FAKESETUP ran [%s] in [%s]\n", self, cwd);
    OutputDebugStringW(msg);
    char u[4400];
    int len = WideCharToMultiByte(CP_UTF8, 0, msg, -1, u, sizeof u, NULL, NULL);
    HANDLE out = GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD done;
    if (len > 1 && out && out != INVALID_HANDLE_VALUE) WriteFile(out, u, (DWORD)(len - 1), &done, NULL);
    wchar_t tmp[MAX_PATH + 32];
    DWORD n = GetTempPathW(MAX_PATH, tmp);
    if (n && n < MAX_PATH) {
        lstrcatW(tmp, L"fake-setup-ran.txt");
        HANDLE f = CreateFileW(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (f != INVALID_HANDLE_VALUE) {
            if (len > 1) WriteFile(f, u, (DWORD)(len - 1), &done, NULL);
            CloseHandle(f);
        }
    }
    return 0;
}
