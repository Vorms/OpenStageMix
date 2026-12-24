#include "playout_task.h"

#include "config.h"
#include "esp_check.h"

void PlayoutTask::begin() {
    const BaseType_t created =
        xTaskCreatePinnedToCore(taskEntry, "playout", PLAYOUT_TASK_STACK_BYTES, this,
                                PLAYOUT_TASK_PRIORITY, &task_, PLAYOUT_TASK_CORE);
    ESP_ERROR_CHECK(created == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);

    esp_timer_create_args_t arguments = {};
    arguments.callback = onTimer;
    arguments.arg = this;
    arguments.name = "playout";
    ESP_ERROR_CHECK(esp_timer_create(&arguments, &timer_));
    ESP_ERROR_CHECK(esp_timer_start_periodic(timer_, PLAYOUT_TICK_US));
}

void PlayoutTask::onTimer(void* self) { xTaskNotifyGive(static_cast<PlayoutTask*>(self)->task_); }

void PlayoutTask::taskEntry(void* self) { static_cast<PlayoutTask*>(self)->run(); }

void PlayoutTask::run() {
    engine_.start(esp_timer_get_time());
    while (true) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);  // dort jusqu'au prochain réveil
        engine_.advanceTo(esp_timer_get_time());
    }
}
