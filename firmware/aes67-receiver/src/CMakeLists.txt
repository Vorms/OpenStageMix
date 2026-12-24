idf_component_register(
    SRCS "main.cpp"
         "jitter_buffer.cpp" "level_meter.cpp" "monitor.cpp" "playout_engine.cpp"
         "rtp_packet.cpp" "rtp_session.cpp"
         "playout_task.cpp" "rtp_receiver.cpp" "wifi_station.cpp"
    INCLUDE_DIRS "."
    REQUIRES esp_wifi esp_event esp_netif esp_timer lwip nvs_flash)
