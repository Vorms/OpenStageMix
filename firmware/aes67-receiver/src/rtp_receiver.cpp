#include "rtp_receiver.h"

#include <cerrno>

#include "config.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/sockets.h"

namespace {

constexpr char kTag[] = "rtp";

}  // namespace

RtpReceiver::RtpReceiver(RtpSession& session, size_t maxDatagramBytes)
    : session_(session), datagram_(maxDatagramBytes) {}

void RtpReceiver::begin(uint16_t port, const char* multicastGroup) {
    openSocket(port, multicastGroup);
    const BaseType_t created =
        xTaskCreatePinnedToCore(taskEntry, "rtp_receiver", RECEIVER_TASK_STACK_BYTES, this,
                                RECEIVER_TASK_PRIORITY, nullptr, RECEIVER_TASK_CORE);
    ESP_ERROR_CHECK(created == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}

void RtpReceiver::openSocket(uint16_t port, const char* multicastGroup) {
    socket_ = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    ESP_ERROR_CHECK(socket_ >= 0 ? ESP_OK : ESP_FAIL);

    // Écoute toutes les adresses : l'unicast et le multicast arrivent au même endroit.
    sockaddr_in address = {};
    address.sin_family = AF_INET;
    address.sin_port = htons(port);
    address.sin_addr.s_addr = htonl(INADDR_ANY);
    ESP_ERROR_CHECK(bind(socket_, reinterpret_cast<sockaddr*>(&address), sizeof(address)) == 0
                        ? ESP_OK : ESP_FAIL);

    // L'abonnement (IGMP) demande au routeur de nous envoyer ce groupe multicast.
    ip_mreq membership = {};
    membership.imr_multiaddr.s_addr = inet_addr(multicastGroup);
    membership.imr_interface.s_addr = htonl(INADDR_ANY);
    if (setsockopt(socket_, IPPROTO_IP, IP_ADD_MEMBERSHIP, &membership, sizeof(membership)) != 0)
        ESP_LOGW(kTag, "Abonnement a %s refuse (errno %d) : unicast seulement", multicastGroup, errno);
}

void RtpReceiver::taskEntry(void* self) { static_cast<RtpReceiver*>(self)->run(); }

void RtpReceiver::run() {
    while (true) {
        const int size = recv(socket_, datagram_.data(), datagram_.size(), 0);
        if (size < 0) {
            ESP_LOGW(kTag, "Erreur de reception (errno %d)", errno);
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        session_.handleDatagram(datagram_.data(), size_t(size), esp_timer_get_time());
    }
}
