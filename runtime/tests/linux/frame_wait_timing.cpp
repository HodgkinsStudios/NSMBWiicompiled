#include "guest_frame_wait.h"

#include <initializer_list>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

namespace {
enum class Service { Retrace, Alarm, Audio };
std::vector<Service> calls;
bool failAlarm = false;
bool interruptsEnabled = true;
bool advancingRetrace = false;
AuroraFrameWorkerWaitCallback callback = nullptr;

void Check(std::initializer_list<Service> expected) {
    if (calls != std::vector<Service>(expected)) {
        throw std::runtime_error("Unexpected frame wait timing service order");
    }
    calls.clear();
}
} // namespace

void aurora_set_frame_worker_wait_callback(AuroraFrameWorkerWaitCallback next) {
    callback = next;
}

bool Memory::Contains(uint32_t address, size_t length) {
    constexpr uint32_t stackBottom = 0x80FFF000;
    constexpr uint32_t stackTop = 0x81001000;
    return address >= stackBottom && static_cast<uint64_t>(address) + length <= stackTop;
}

bool OS_HLE_InterruptsEnabled() noexcept { return interruptsEnabled; }
bool VI_HLE_IsAdvancingRetrace() { return advancingRetrace; }

void VI_HLE_ProcessRetracesDeferred(int limit) {
    if (limit != 8) {
        throw std::runtime_error("Unexpected retrace work limit");
    }
    calls.push_back(Service::Retrace);
    // Simulate a VI callback that reaches another renderer wait.
    if (calls.size() == 1) {
        callback();
    }
}

extern "C" void OS_HLE_ProcessAlarmsDeferred(int limit) {
    if (limit != 8) {
        throw std::runtime_error("Unexpected alarm work limit");
    }
    calls.push_back(Service::Alarm);
    if (failAlarm) {
        throw 1;
    }
}

void Audio_HLE_PollDeferred() {
    calls.push_back(Service::Audio);
}

int main() {
    try {
        {
            GuestFrameWaitTimingScope disabled(false);
            if (callback != nullptr) throw std::runtime_error("Disabled wait timing was registered");
        }
        CpuContext cpu{};
        {
            GuestFrameWaitTimingScope enabled(true);
            if (callback == nullptr) throw std::runtime_error("Wait timing was not registered");
            callback();
            Check({});
            CpuContextScope context(&cpu);
            callback();
            Check({});
            for (const auto sp : {0x81000001u, 0x80FFF000u, 0x81001000u, 0xCC000000u}) {
                cpu.gpr[1] = sp;
                callback();
                Check({});
            }
            cpu.gpr[1] = 0x81000000;
            std::thread other([] {
                CpuContext otherCpu{};
                otherCpu.gpr[1] = 0x81000000;
                CpuContextScope context(&otherCpu);
                GuestFrameWaitTimingScope contender(true);
                callback();
            });
            other.join();
            Check({});
            interruptsEnabled = false;
            callback();
            Check({});
            interruptsEnabled = true;
            advancingRetrace = true;
            callback();
            Check({});
            advancingRetrace = false;
            {
                GuestFrameWaitTimingScope nested(true);
            }
            if (callback == nullptr) throw std::runtime_error("Nested scope disarmed the producer");
            callback();
            Check({Service::Retrace, Service::Alarm, Service::Audio});
            failAlarm = true;
            callback();
            Check({Service::Retrace, Service::Alarm});
            callback();
            Check({});
            try {
                GuestFrameWaitTimingScope::RethrowPendingError();
                throw std::runtime_error("Expected the alarm failure to propagate");
            } catch (int) {
                Check({});
            }
            failAlarm = false;
            callback();
            Check({Service::Retrace, Service::Alarm, Service::Audio});
        }
        if (callback != nullptr) throw std::runtime_error("Wait timing survived scope teardown");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
