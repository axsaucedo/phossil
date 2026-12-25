// A fake agent for a ph of our own: it has the name and the session file of Claude Code and says one state, as Claude Code does (OSC 7501).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int main(int n, char **a) {   // claude SESSION STATE [KIND MESSAGE_IN_BASE64]
  if (n < 3) return 2;
  char path[2000]; const char *dir = getenv("CLAUDE_CONFIG_DIR"); if (!dir) return 3;
  snprintf(path, sizeof path, "%s/sessions/%d.json", dir, getpid()); FILE *f = fopen(path, "w"); if (!f) return 4;
  fprintf(f, "{\"pid\":%d,\"sessionId\":\"%s\"}", getpid(), a[1]); fclose(f);
  sleep(2); printf("\033]7501;state=working\033\\made up\r\n"); fflush(stdout); sleep(1);
  printf("\033]7501;state=%s", a[2]); if (n > 4) printf(":kind=%s:msg=%s", a[3], a[4]); printf("\033\\"); fflush(stdout);
  while (getppid() != 1) sleep(1);
  unlink(path); return 0;
}
