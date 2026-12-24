#include "wifi_station.h"

#include <cstring>

#include "esp_log.h"
#include "esp_wifi.h"
#include "nvs_flash.h"

namespace {

constexpr char        kTag[] = "wifi";
constexpr EventBits_t kHasIp = BIT0;

// Le pilote Wi-Fi garde ses réglages radio en mémoire flash (NVS).
void initFlashStorage() {
    esp_err_t result = nvs_flash_init();
    if (result == ESP_ERR_NVS_NO_FREE_PAGES || result == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        result = nvs_flash_init();
    }
    ESP_ERROR_CHECK(result);
}

}  // namespace

void WifiStation::begin(const char* ssid, const char* password) {
    initFlashStorage();
    events_ = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    interface_ = esp_netif_create_default_wifi_sta();

    const wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, onEvent, this));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, onEvent, this));

    wifi_config_t config = {};
    strlcpy(reinterpret_cast<char*>(config.sta.ssid), ssid, sizeof(config.sta.ssid));
    strlcpy(reinterpret_cast<char*>(config.sta.password), password, sizeof(config.sta.password));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &config));

    // L'économie d'énergie endort la radio entre deux balises du routeur (environ
    // 100 ms) : les paquets arriveraient par groupes, ce qui est inutilisable pour du son.
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_start());
}

void WifiStation::waitForIp() {
    xEventGroupWaitBits(events_, kHasIp, pdFALSE, pdTRUE, portMAX_DELAY);
}

std::string WifiStation::ipAddress() const {
    esp_netif_ip_info_t info = {};
    char text[16] = "0.0.0.0";
    if (esp_netif_get_ip_info(interface_, &info) == ESP_OK)
        esp_ip4addr_ntoa(&info.ip, text, sizeof(text));
    return text;
}

void WifiStation::onEvent(void* self, esp_event_base_t base, int32_t id, void* data) {
    auto* station = static_cast<WifiStation*>(self);
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        const auto* event = static_cast<const wifi_event_sta_disconnected_t*>(data);
        ESP_LOGW(kTag, "Deconnecte (raison %d), nouvel essai", event->reason);
        xEventGroupClearBits(station->events_, kHasIp);
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        xEventGroupSetBits(station->events_, kHasIp);
    }
}
