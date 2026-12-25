// Récepteur de validation : reçoit en Wi-Fi le son RTP du simulateur OpenStageMix,
// le décode, le lit au bon rythme sans DAC, et affiche les mesures.
//
//   RtpReceiver -> RtpSession -> JitterBuffer -> PlayoutEngine -> LevelMeter
//   (UDP, coeur 0)  (décodage)     (réserve)      (coeur 1)         (mesure)
#include <cstdio>

#include "config.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "jitter_buffer.h"
#include "level_meter.h"
#include "monitor.h"
#include "playout_engine.h"
#include "playout_task.h"
#include "rtp_receiver.h"
#include "rtp_session.h"
#include "stream_format.h"
#include "wifi_station.h"

#if __has_include("wifi_secrets.h")
#include "wifi_secrets.h"
#else
#error "Copier src/wifi_secrets.example.h sous le nom src/wifi_secrets.h et y mettre le Wi-Fi."
#endif

namespace {

constexpr StreamFormat kFormat = {STREAM_SAMPLE_RATE_HZ, STREAM_CHANNELS, STREAM_BITS_PER_SAMPLE,
                                  STREAM_FRAMES_PER_PACKET};
constexpr size_t kReservePackets = kFormat.packetsForMs(JITTER_RESERVE_MS);
constexpr size_t kRtpHeaderBytes = 12;

// Un mauvais réglage de config.h est refusé dès la compilation.
static_assert(STREAM_BITS_PER_SAMPLE == 16 || STREAM_BITS_PER_SAMPLE == 24,
              "STREAM_BITS_PER_SAMPLE : 16 ou 24");
static_assert(STREAM_CHANNELS >= 1 && STREAM_CHANNELS <= 8, "STREAM_CHANNELS : de 1 a 8");
static_assert(kFormat.payloadBytes() + kRtpHeaderBytes <= RTP_MAX_DATAGRAM_BYTES,
              "Paquet trop grand pour le reseau : reduire les canaux ou la duree du paquet");
static_assert((JITTER_CAPACITY_PACKETS & (JITTER_CAPACITY_PACKETS - 1)) == 0,
              "JITTER_CAPACITY_PACKETS : une puissance de 2");
static_assert(kReservePackets >= 1 && kReservePackets * 2 <= JITTER_CAPACITY_PACKETS,
              "JITTER_CAPACITY_PACKETS doit valoir au moins le double de la reserve");

void printInstructions(const char* ipAddress) {
    std::printf("\nRecepteur pret : %s, port %d\n", ipAddress, RTP_PORT);
    std::printf("Format attendu : L%d, %d canaux, %d trames par paquet, reserve %d ms\n",
                STREAM_BITS_PER_SAMPLE, STREAM_CHANNELS, STREAM_FRAMES_PER_PACKET, JITTER_RESERVE_MS);
    std::printf("VS Code   : mettre %s dans openstagemix.ipCarte, puis lancer le simulateur.\n", ipAddress);
    std::printf("PowerShell, dans simulator\\src :\n"
                "  py -3 OpenStageMix.py --channels %d --bits %d --packet-us %d "
                "--port %d --unicast %s\n\n",
                STREAM_CHANNELS, STREAM_BITS_PER_SAMPLE,
                STREAM_FRAMES_PER_PACKET * 1000 / (STREAM_SAMPLE_RATE_HZ / 1000), RTP_PORT, ipAddress);
}

}  // namespace

extern "C" void app_main() {
    // « static » : ces objets vivent aussi longtemps que les tâches qui les utilisent,
    // et ne prennent pas de place sur la pile de app_main.
    static JitterBuffer  buffer(kFormat, JITTER_CAPACITY_PACKETS, kReservePackets);
    static LevelMeter    meter(kFormat);
    static RtpSession    session(kFormat, RTP_PAYLOAD_TYPE, buffer);
    static PlayoutEngine engine(kFormat, buffer, meter);
    static Monitor       monitor(kFormat, buffer, session, meter);
    static WifiStation   wifi;
    static RtpReceiver   receiver(session, RTP_MAX_DATAGRAM_BYTES);
    static PlayoutTask   playout(engine);

    std::printf("Connexion au Wi-Fi \"%s\"...\n", WIFI_SSID);
    wifi.begin(WIFI_SSID, WIFI_PASSWORD);
    wifi.waitForIp();

    playout.begin();
    receiver.begin(RTP_PORT, RTP_MULTICAST_GROUP);
    printInstructions(wifi.ipAddress().c_str());

    // app_main sert ensuite de tâche d'affichage, à basse priorité.
    while (true) {
        vTaskDelay(pdMS_TO_TICKS(MONITOR_PERIOD_MS));
        std::fputs(monitor.report(esp_timer_get_time()).c_str(), stdout);
    }
}
