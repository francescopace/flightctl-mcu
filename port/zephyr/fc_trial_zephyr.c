/* MCUboot restores the previous image when an unconfirmed trial resets. */
#ifdef __ZEPHYR__
#include <zephyr/dfu/mcuboot.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>
#endif

#include "fc_agent.h"
#include "fc_port.h"

static void expire_trial(struct k_work *work)
{
    if (fc_port_ota_pending_verify()) {
        fc_port_reboot();
    }
}

static K_WORK_DELAYABLE_DEFINE(trial_deadline, expire_trial);

/* APPLICATION runs with the kernel and flash drivers ready, before main
 * can block on storage, Wi-Fi association or time synchronization. */
static int start_trial(void)
{
    int seconds = CONFIG_FC_OTA_VERIFY_TIMEOUT > 0 ? CONFIG_FC_OTA_VERIFY_TIMEOUT : FC_OTA_VERIFY_DEFAULT_S;
    if (fc_port_ota_pending_verify() && k_work_schedule(&trial_deadline, K_SECONDS(seconds)) < 0) {
        fc_port_reboot();
    }
    return 0;
}

SYS_INIT(start_trial, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);

int fc_port_ota_confirm(void)
{
    /* Let an expiry already in progress finish before writing the flag. */
    struct k_work_sync sync;
    k_work_cancel_delayable_sync(&trial_deadline, &sync);
    int rc = boot_write_img_confirmed();
    if (rc != 0 || fc_port_ota_pending_verify()) {
        fc_port_log(FC_LOG_ERROR, "ota: cannot confirm the running image (%d)", rc);
        return -1;
    }
    return 0;
}
