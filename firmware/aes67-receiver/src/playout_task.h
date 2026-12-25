// Tâche qui réveille la lecture à intervalle régulier.
#pragma once
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "playout_engine.h"

class PlayoutTask {
public:
    explicit PlayoutTask(PlayoutEngine& engine) : engine_(engine) {}

    void begin();

private:
    static void taskEntry(void* self);
    static void onTimer(void* self);
    void        run();

    PlayoutEngine&     engine_;
    TaskHandle_t       task_ = nullptr;
    esp_timer_handle_t timer_ = nullptr;
};
