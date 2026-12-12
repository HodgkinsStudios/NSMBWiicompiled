#include "presentation_deadline.hpp"

#include <chrono>
#include <deque>
#include <initializer_list>
#include <iostream>
#include <stdexcept>

namespace {
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

struct Job {
    Clock::time_point presentAt;
};

void Check(std::initializer_list<Clock::time_point> deadlines, Clock::time_point now,
           std::initializer_list<Clock::time_point> expected) {
    std::deque<Job> jobs;
    for (const auto deadline : deadlines) {
        jobs.push_back({deadline});
    }
    const auto discarded = aurora::discard_obsolete_presents(jobs, now);
    if (discarded != deadlines.size() - expected.size() || jobs.size() != expected.size()) {
        throw std::runtime_error("Unexpected presentation queue size");
    }
    auto job = jobs.begin();
    for (const auto deadline : expected) {
        if (job++->presentAt != deadline) {
            throw std::runtime_error("Unexpected presentation deadline retained");
        }
    }
}
} // namespace

int main() {
    try {
        const Clock::time_point t{1s};
        const auto next = t + 16ms;
        const auto third = t + 32ms;
        const auto fourth = t + 48ms;
        Check({}, t, {});
        Check({t}, t + 400ms, {t});
        Check({t, next, third}, t - 1ms, {t, next, third});
        Check({t, next, third, fourth}, t + 46ms, {third, fourth});
        Check({t, next, third}, third, {third});
        Check({t, t, next}, t, {t, next});
        Check({t, {}, next, third}, t + 60ms, {t, {}, next, third});
        Check({{}, t, next}, t + 60ms, {{}, t, next});
        Check({next, t, third}, t + 60ms, {next, t, third});
    } catch (const std::runtime_error& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
