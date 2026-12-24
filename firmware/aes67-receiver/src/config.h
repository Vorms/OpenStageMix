// Tous les réglages du récepteur sont ici.
#pragma once

// --- Format du son -----------------------------------------------------------
// Doit correspondre exactement aux options du simulateur OpenStageMix.py.
#define STREAM_SAMPLE_RATE_HZ     48000   // fixe dans le simulateur
#define STREAM_CHANNELS           2       // --channels
#define STREAM_BITS_PER_SAMPLE    16      // --bits : 16 (L16) ou 24 (L24)
#define STREAM_FRAMES_PER_PACKET  48      // --packet-us 1000 : 48 ; 333 : 16 ; 250 : 12 ; 125 : 6

// --- Réseau ------------------------------------------------------------------
#define RTP_PORT                  5004           // --port
#define RTP_PAYLOAD_TYPE          96             // numéro de format annoncé dans le SDP
#define RTP_MULTICAST_GROUP       "239.69.0.1"   // premier flux ; l'unicast marche aussi
#define RTP_MAX_DATAGRAM_BYTES    1500           // plus grand paquet accepté

// --- File de réception (jitter buffer) ---------------------------------------
// Réserve : son accumulé avant de commencer à lire. C'est le réglage à réduire
// peu à peu : 20 ms, puis 10, puis 5.
#define JITTER_RESERVE_MS         20
// Nombre de cases de la file : une puissance de 2, au moins le double de la réserve.
#define JITTER_CAPACITY_PACKETS   64

// --- Surveillance ------------------------------------------------------------
#define MONITOR_PERIOD_MS         1000

// --- Tâches FreeRTOS ---------------------------------------------------------
// Le Wi-Fi tourne sur le coeur 0. La lecture a le coeur 1 et passe avant
// l'affichage, qui ne doit jamais retarder le son.
#define RECEIVER_TASK_CORE        0
#define RECEIVER_TASK_PRIORITY    17
#define RECEIVER_TASK_STACK_BYTES 6144
#define PLAYOUT_TASK_CORE         1
#define PLAYOUT_TASK_PRIORITY     20
#define PLAYOUT_TASK_STACK_BYTES  4096
#define PLAYOUT_TICK_US           1000    // réveil de la tâche de lecture
