#pragma once

#include <chrono>
#include <cstddef>

namespace aurora {

// Keep the latest due job at the front. A future deadline, an unscheduled job,
// or a schedule reset ends the run of jobs that can be coalesced.
template <typename Queue>
std::size_t discard_obsolete_presents(Queue& jobs, std::chrono::steady_clock::time_point now) {
  using TimePoint = std::chrono::steady_clock::time_point;
  std::size_t discarded = 0;
  while (jobs.size() > 1) {
    const auto first = jobs.front().presentAt;
    const auto next = jobs[1].presentAt;
    if (first == TimePoint{} || next == TimePoint{} || next < first || next > now) {
      break;
    }
    jobs.pop_front();
    ++discarded;
  }
  return discarded;
}

} // namespace aurora
