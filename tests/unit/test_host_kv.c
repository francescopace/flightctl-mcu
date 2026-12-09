#include <stdlib.h>
#include <unistd.h>

#include "fc_port.h"
#include "test.h"

void fc_port_host_init(const char *data_dir, int debug);

static void kv_get_distinguishes_directories_from_files_and_missing_keys(void)
{
    char dir[] = "host-kv-XXXXXX";
    if (mkdtemp(dir) == NULL) {
        perror("mkdtemp");
        t_failures++;
        return;
    }
    fc_port_host_init(dir, 0);

    char *value = NULL;
    size_t len = 0;
    CHECK_INT(fc_port_kv_get("files", &value, &len), -1);
    CHECK_INT(fc_port_kv_get("missing", &value, &len), FC_KV_MISSING);

    const char data[] = {'a', '\0', 'b'};
    CHECK_INT(fc_port_kv_set("value", data, sizeof(data)), 0);
    int rc = fc_port_kv_get("value", &value, &len);
    CHECK_INT(rc, 0);
    if (rc == 0) {
        CHECK_INT(len, sizeof(data));
        CHECK(len == sizeof(data) && memcmp(value, data, len) == 0 && value[len] == '\0');
        free(value);
    }
    CHECK_INT(fc_port_kv_del("value"), 0);
    char files[sizeof(dir) + sizeof("/files")];
    snprintf(files, sizeof(files), "%s/files", dir);
    CHECK_INT(rmdir(files), 0);
    CHECK_INT(rmdir(dir), 0);
}

int main(void)
{
    RUN(kv_get_distinguishes_directories_from_files_and_missing_keys);
    return TEST_RESULT();
}
