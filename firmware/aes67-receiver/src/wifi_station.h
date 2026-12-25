// Connexion au réseau Wi-Fi existant, avec reconnexion automatique.
#pragma once
#include <string>

#include "esp_event.h"
#include "esp_netif.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"

class WifiStation {
public:
    // Démarre le Wi-Fi. À appeler une seule fois.
    void begin(const char* ssid, const char* password);

    // Attend que le routeur ait donné une adresse IP.
    void waitForIp();

    std::string ipAddress() const;

private:
    static void onEvent(void* self, esp_event_base_t base, int32_t id, void* data);

    esp_netif_t*       interface_ = nullptr;
    EventGroupHandle_t events_ = nullptr;
};
