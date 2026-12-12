#pragma once

#include <aurora/aurora.h>
#include <atomic>
#include <exception>
#include <utility>
#include "hle_stubs.h"
#include "isa/ppc_isa_context.h"
#include "memory.h"

class GuestFrameWaitTimingScope {
public:
    explicit GuestFrameWaitTimingScope(bool enabled) {
        if (enabled && !registered_.exchange(true, std::memory_order_acq_rel)) {
            producer_ = this;
            aurora_set_frame_worker_wait_callback(Service);
        }
    }

    ~GuestFrameWaitTimingScope() {
        if (producer_ == this) {
            aurora_set_frame_worker_wait_callback(nullptr);
            producer_ = nullptr;
            registered_.store(false, std::memory_order_release);
        }
    }

    GuestFrameWaitTimingScope(const GuestFrameWaitTimingScope&) = delete;
    GuestFrameWaitTimingScope& operator=(const GuestFrameWaitTimingScope&) = delete;

    static void RethrowPendingError() {
        if (producer_ != nullptr && producer_->error_) {
            std::rethrow_exception(std::exchange(producer_->error_, {}));
        }
    }

private:
    static void Service() noexcept {
        auto* producer = producer_;
        const auto* cpu = TryGetCpuContext();
        if (producer == nullptr || producer->servicing_ || producer->error_ || cpu == nullptr ||
            !OS_HLE_InterruptsEnabled() || VI_HLE_IsAdvancingRetrace()) {
            return;
        }

        // PPC stack linkage uses an aligned back chain and saved LR. Check
        // the current linkage and room for a frame below it in guest RAM.
        constexpr uint32_t linkageSize = 8;
        const uint32_t sp = cpu->gpr[1];
        if (sp < linkageSize || sp % linkageSize != 0 ||
            !Memory::Contains(sp - linkageSize, 2 * linkageSize)) {
            return;
        }

        producer->servicing_ = true;
        try {
            VI_HLE_ProcessRetracesDeferred(8);
            OS_HLE_ProcessAlarmsDeferred(8);
            Audio_HLE_PollDeferred();
        } catch (...) {
            // Aurora's worker waits are noexcept. Report the original failure
            // at the next runtime boundary after the renderer wait unwinds.
            producer->error_ = std::current_exception();
        }
        producer->servicing_ = false;
    }

    static inline thread_local GuestFrameWaitTimingScope* producer_ = nullptr;
    static inline std::atomic_bool registered_{false};
    bool servicing_ = false;
    std::exception_ptr error_;
};
