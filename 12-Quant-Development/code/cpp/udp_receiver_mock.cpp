// qp-examples: no-run (opens a multicast UDP socket and blocks; tests/test_udp_receiver_mock.cpp covers its logic)
#include <iostream>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <cstring>
#include <vector>

#include "udp_receiver_mock.hpp"

/**
 * Mock UDP Multicast Receiver for Market Data.
 * 
 * In HFT, Market Data (e.g., NASDAQ TotalView-ITCH) is typically 
 * delivered via UDP Multicast.
 * 
 * Key Concepts:
 * 1. A UDP socket bound to the feed port with SO_REUSEADDR.
 * 2. UDP Multicast Group joining (IP_ADD_MEMBERSHIP).
 * 3. Length-checked parsing of raw bytes with memcpy, never a pointer cast.
 * The socket here is blocking; a production handler busy-polls a non-blocking
 * socket or bypasses the kernel.
 *
 * The MarketUpdate layout and parse_market_update() helper live in
 * udp_receiver_mock.hpp so they can be exercised by unit tests in
 * tests/test_udp_receiver_mock.cpp without opening sockets.
 */

class MarketDataReceiver {
private:
    int sockfd;
    struct sockaddr_in addr;

public:
    MarketDataReceiver(const char* ip, int port) {
        // 1. Create UDP Socket
        sockfd = socket(AF_INET, SOCK_DGRAM, 0);
        if (sockfd < 0) {
            perror("socket");
            exit(1);
        }

        // 2. Allow multiple sockets to use the same PORT
        int reuse = 1;
        if (setsockopt(sockfd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse)) < 0) {
            perror("SO_REUSEADDR");
            exit(1);
        }

        // 3. Setup Address
        memset(&addr, 0, sizeof(addr));
        addr.sin_family = AF_INET;
        addr.sin_addr.s_addr = htonl(INADDR_ANY); 
        addr.sin_port = htons(port);

        // 4. Bind
        if (bind(sockfd, (struct sockaddr*)&addr, sizeof(addr)) < 0) {
            perror("bind");
            exit(1);
        }

        // 5. Join the multicast group on the default interface. Production feed handlers pin
        //    the interface (the NIC facing the exchange) instead of INADDR_ANY.
        struct ip_mreq mreq {};
        mreq.imr_multiaddr.s_addr = inet_addr(ip);
        mreq.imr_interface.s_addr = htonl(INADDR_ANY);
        if (setsockopt(sockfd, IPPROTO_IP, IP_ADD_MEMBERSHIP, &mreq, sizeof(mreq)) < 0) {
            perror("IP_ADD_MEMBERSHIP");
            exit(1);
        }
        
        std::cout << "Listening for Market Data on " << ip << ":" << port << "..." << std::endl;
    }

    // The object owns the descriptor: copying it would close the socket twice.
    MarketDataReceiver(const MarketDataReceiver&) = delete;
    MarketDataReceiver& operator=(const MarketDataReceiver&) = delete;

    void receive_loop() {
        char buffer[1024];
        struct sockaddr_in from;

        while (true) {
            socklen_t fromlen = sizeof(from);  // value-result argument: reset before every call
            ssize_t n = recvfrom(sockfd, buffer, sizeof(buffer), 0, (struct sockaddr*)&from, &fromlen);
            if (n < 0) break;

            MarketUpdate update;
            ParseStatus status = parse_market_update(buffer, static_cast<std::size_t>(n), update);
            if (status == ParseStatus::Ok) {
                process_update(update);
            } else {
                std::cerr << "Dropping malformed datagram (status="
                          << static_cast<int>(status) << ", bytes=" << n << ")"
                          << std::endl;
            }
        }
    }

    void process_update(const MarketUpdate& update) {
        std::cout << "Msg: " << update.msg_type 
                  << " | SymID: " << update.symbol_id 
                  << " | Price: " << update.price / 10000.0 
                  << " | Qty: " << update.quantity << std::endl;
    }

    ~MarketDataReceiver() {
        close(sockfd);
    }
};

int main() {
    // The receiver needs a live multicast stream, so it is left commented out;
    // the parsing logic is tested in tests/test_udp_receiver_mock.cpp.
    std::cout << "--- UDP Market Data Feed Handler Mock ---" << std::endl;
    // MarketDataReceiver receiver("233.0.0.1", 12345);
    // receiver.receive_loop();
    return 0;
}
