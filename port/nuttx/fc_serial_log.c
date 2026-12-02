#include <nuttx/config.h>
#include <nuttx/syslog/ramlog.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <sys/stat.h>
#include <unistd.h>

#define AGENT_LOG_DEVICE "/dev/fclog"

static void copy_agent_log(int in, int out)
{
    char data[128];
    for (;;) {
        ssize_t n = read(in, data, sizeof(data));
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return;
        for (ssize_t sent = 0; sent < n;) {
            ssize_t part = write(out, data + sent, n - sent);
            if (part < 0 && errno == EINTR) continue;
            if (part <= 0) return;
            sent += part;
        }
    }
}

/* This thread belongs to the agent's task group. A restarted agent gets a
 * new reader; the registered RAMLOG device and its backing store survive. */
static void *forward_agent_log(void *arg)
{
    (void)arg;
    for (;;) {
        int in = open(AGENT_LOG_DEVICE, O_RDONLY);
        int out = open("/dev/console", O_WRONLY);
        if (in >= 0 && out >= 0) copy_agent_log(in, out);
        if (out >= 0) close(out);
        if (in >= 0) close(in);
        sleep(1);
    }
    return NULL;
}

static bool is_console(int fd, const struct stat *console)
{
    struct stat dest;
    return fstat(fd, &dest) == 0 && S_ISCHR(dest.st_mode) &&
           dest.st_dev == console->st_dev && dest.st_ino == console->st_ino;
}

int fc_nuttx_attach_log(void)
{
    static uint32_t buffer[256];
    struct stat console;
    if (stat("/dev/console", &console) < 0) return 0;
    bool redirect_stdout = is_console(STDOUT_FILENO, &console);
    bool redirect_stderr = is_console(STDERR_FILENO, &console);
    if (!redirect_stdout && !redirect_stderr) return 0;

    int fd = open(AGENT_LOG_DEVICE, O_WRONLY);
    if (fd < 0 && errno == ENOENT) {
        ramlog_register(AGENT_LOG_DEVICE, (char *)buffer, sizeof(buffer));
        fd = open(AGENT_LOG_DEVICE, O_WRONLY);
    }
    bool have_log = fd >= 0;
    if (!have_log) fd = open("/dev/null", O_WRONLY);
    if (fd < 0) return -1;
    bool redirected = (!redirect_stdout || dup2(fd, STDOUT_FILENO) >= 0) &&
                      (!redirect_stderr || dup2(fd, STDERR_FILENO) >= 0);
    close(fd);
    if (!redirected) return -1;
    if (have_log) {
        pthread_t thread;
        if (pthread_create(&thread, NULL, forward_agent_log, NULL) == 0) {
            pthread_detach(thread);
        }
    }
    return 0;
}
