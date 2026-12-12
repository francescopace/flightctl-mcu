/* Run the trial timer without a network, an agent thread or a clock. */
#include "port_stub.h"
#include "test.h"

#define SYS_INIT(fn, level, priority) static int (*const init_##level)(void) = fn
#define CONFIG_FC_OTA_VERIFY_TIMEOUT 37
#define K_SECONDS(s) (s)

struct k_work {
    void (*handler)(struct k_work *);
};
struct k_work_sync {
    int unused;
};
#define K_WORK_DELAYABLE_DEFINE(name, callback) struct k_work name = {.handler = callback}

static struct k_work *queued;
static int delay, fail_schedule;
static int write_result, keep_pending;

static int k_work_schedule(struct k_work *work, int seconds)
{
    if (fail_schedule) {
        return -1;
    }
    delay = seconds;
    queued = work;
    return 1;
}

static void k_work_cancel_delayable_sync(struct k_work *work, struct k_work_sync *sync)
{
    CHECK(queued == work);
    queued = NULL;
}

static int boot_write_img_confirmed(void)
{
    CHECK(queued == NULL);
    if (!keep_pending) {
        stub_ota_pending_verify = 0;
    }
    return write_result;
}

/* The in-memory port linked by the test suite also supplies this name. */
#define fc_port_ota_confirm zephyr_confirm
#include "../../port/zephyr/fc_trial_zephyr.c"
#undef fc_port_ota_confirm

static void boot(int pending, int fail)
{
    stub_reset();
    queued = NULL;
    delay = 0;
    fail_schedule = fail;
    write_result = keep_pending = 0;
    stub_ota_pending_verify = pending;
    CHECK_INT(init_APPLICATION(), 0); /* registered before main, even if the network never comes up */
}

static void expire(void)
{
    struct k_work *work = queued;
    queued = NULL;
    if (work) {
        work->handler(work);
    }
}

static void a_trial_resets_even_if_the_agent_never_starts(void)
{
    boot(1, 0);
    CHECK_INT(delay, CONFIG_FC_OTA_VERIFY_TIMEOUT);
    CHECK_INT(stub_reboots, 0);
    expire();
    CHECK_INT(stub_reboots, 1);
}

static void a_confirmed_boot_needs_no_timer(void)
{
    boot(0, 0);
    CHECK(queued == NULL);
    CHECK_INT(stub_reboots, 0);
}

static void confirmation_cancels_the_timer_before_writing_flash(void)
{
    boot(1, 0);
    CHECK_INT(zephyr_confirm(), 0);
    CHECK_INT(stub_ota_pending_verify, 0);
    CHECK(queued == NULL);
    expire();
    CHECK_INT(stub_reboots, 0);
}

static void confirmation_requires_a_successful_write_and_readback(void)
{
    boot(1, 0);
    write_result = -1;
    CHECK_INT(zephyr_confirm(), -1);
    boot(1, 0);
    keep_pending = 1;
    CHECK_INT(zephyr_confirm(), -1);
}

static void expiry_rechecks_the_running_image(void)
{
    boot(1, 0);
    CHECK(queued != NULL);
    stub_ota_pending_verify = 0;
    expire();
    CHECK_INT(stub_reboots, 0);
}

static void a_trial_without_a_timer_resets_immediately(void)
{
    boot(1, 1);
    CHECK_INT(stub_reboots, 1);
}

int main(void)
{
    RUN(a_trial_resets_even_if_the_agent_never_starts);
    RUN(a_confirmed_boot_needs_no_timer);
    RUN(confirmation_cancels_the_timer_before_writing_flash);
    RUN(confirmation_requires_a_successful_write_and_readback);
    RUN(expiry_rechecks_the_running_image);
    RUN(a_trial_without_a_timer_resets_immediately);
    return TEST_RESULT();
}
