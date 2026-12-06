// Pre-trade risk gateway and order state machine, for
// 12-Quant-Development/13-Risk-Checks-and-Order-Management.md.
//
// What it models:
//   * FIX-style order lifecycle: OrdStatus (tag 39) driven by ExecType (tag 150) on execution
//     reports (35=8) and by order cancel rejects (35=9).
//   * Pre-trade checks in the spirit of SEC Rule 15c3-5(c)(1): kill switch, duplicate ClOrdID,
//     restricted list, max order quantity, price collar against a reference price, max notional,
//     repeated identical orders, message-rate throttle, worst-case position limit and a gross
//     credit limit that counts open orders, not only fills.
//   * Idempotent execution-report handling: duplicates are ignored by ExecID, every report is
//     reconciled against our own CumQty/LeavesQty, and any inconsistency trips the kill switch
//     (fail safe: when the books disagree, stop sending).
//   * The races of the FIX 4.4 order state change matrices (Volume 4, Appendix D, B.1.b to B.1.d):
//     while our cancel or replace is in flight, a report the venue sent before seeing it carries
//     the underlying OrdStatus (New or Partially filled), and one sent after carries Pending Cancel
//     or Pending Replace, which takes precedence even over Filled; both are accepted. An order that
//     fills completely while a cancel is pending stays pending until the venue's cancel reject.
//     A cancel may follow a replace that is still in flight. Its OrigClOrdID is the last ClOrdID
//     the venue has not rejected, which is the replace's own ClOrdID while it is in flight (D.2.a:
//     "last non rejected ClOrdID ... on an optimistic basis"). The order is then Pending Cancel,
//     either set of replace terms can still execute, and the venue answers the two requests
//     separately.
//   * Every order keeps a ledger of the ClOrdIDs sent for it (the new order, each cancel, each
//     replace) with the state of each request: in flight, implied (a new order filled or ended by
//     the venue before its ack), accepted, rejected, or moot (the order ended while the request was
//     in flight). Every inbound message is classified by the order's phase and by the ledger state
//     of the request it names, and one transition table (kTransitions) decides what it does;
//     anything the table does not list is a reconciliation failure. OrdStatus is derived from the
//     phase and the ledger.
//   * A report must also carry the lineage of its event. A fill names the order's current
//     ClOrdID. An answer to our cancel or replace (150=6, 150=E, 150=5, a solicited 150=4) carries
//     in OrigClOrdID the ClOrdID the venue last accepted for the order, which is not always the
//     OrigClOrdID we sent: a cancel chained behind a replace in flight names that replace, and the
//     venue answers it against the replace if it accepted it and against the older ClOrdID if it
//     rejected it. A pending ack carries its own pending OrdStatus, or Pending Cancel when our
//     cancel is also in flight (Pending Cancel outranks Pending New and Pending Replace).
//   * Late answers are counted and ignored: an ack overtaken by a fill or a venue end (an implicit
//     ack), an ack or cancel reject for a request that became moot, a resent cancel reject for a
//     request already rejected. A reject for a request the venue accepted, or for the order itself,
//     is a break.
//   * A Filled order is final unless our own replace raises its quantity: FIX 4.4 lets a venue
//     re-open a filled order that way (Appendix D, C.1.c). Such a replace is risk-checked like any
//     other, its extra quantity counts as open exposure while it is in flight, and its 150=5 moves
//     the order back to Partially filled. Canceled, Rejected and Expired are final.
//   * A message that does not reconcile changes nothing: it is applied to a copy of the order and
//     committed only if the result agrees with the report, so the book the kill switch then
//     cancels from is the last consistent one. Its ExecID is not recorded either, so a resend of
//     it is refused again rather than passed over as a duplicate.
//   * Exposure arithmetic saturates instead of overflowing, so an exposure too large to represent
//     fails the credit check closed. A replace whose worst-case notional cannot be represented is
//     refused outright, before the order's present notional is netted off it.
//
// Prices are integer cents and quantities integer shares, so every check is exact.
// Single-threaded by design: a real gateway pins this to one core and feeds it from a queue.
// Teaching code: strings, node-based maps and a per-message copy of the order keep the logic
// readable. A production gateway keeps the same table and ledger in preallocated flat storage
// with integer ids, running exposure totals instead of scans, and no allocation per message.

#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <limits>
#include <map>
#include <optional>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace oms {

enum class Side : char { Buy = '1', Sell = '2' };  // FIX tag 54 values

// FIX tag 39 values used here.
enum class OrdStatus : char {
    New = '0',
    PartiallyFilled = '1',
    Filled = '2',
    Canceled = '4',
    PendingCancel = '6',
    Rejected = '8',
    PendingNew = 'A',
    Expired = 'C',
    PendingReplace = 'E',
};

// FIX tag 150 values used here (FIX 4.4: Trade = 'F' replaced the old partial-fill/fill values).
enum class ExecType : char {
    New = '0',
    Canceled = '4',
    Replaced = '5',
    PendingCancel = '6',
    Rejected = '8',
    PendingNew = 'A',
    Expired = 'C',
    PendingReplace = 'E',
    Trade = 'F',
};

inline bool isTerminal(OrdStatus s) {
    return s == OrdStatus::Filled || s == OrdStatus::Canceled || s == OrdStatus::Rejected || s == OrdStatus::Expired;
}

// Ended: nothing can bring the order back. Filled is terminal but not ended, because a replace
// that raises the quantity re-opens it (FIX 4.4 Appendix D, C.1.c).
inline bool isEnded(OrdStatus s) {
    return s == OrdStatus::Canceled || s == OrdStatus::Rejected || s == OrdStatus::Expired;
}

inline const char* toString(OrdStatus s) {
    switch (s) {
        case OrdStatus::New: return "New";
        case OrdStatus::PartiallyFilled: return "PartiallyFilled";
        case OrdStatus::Filled: return "Filled";
        case OrdStatus::Canceled: return "Canceled";
        case OrdStatus::PendingCancel: return "PendingCancel";
        case OrdStatus::Rejected: return "Rejected";
        case OrdStatus::PendingNew: return "PendingNew";
        case OrdStatus::Expired: return "Expired";
        case OrdStatus::PendingReplace: return "PendingReplace";
    }
    return "?";
}

enum class RejectReason {
    None,
    KillSwitch,
    DuplicateClOrdId,
    RestrictedSymbol,
    InvalidOrder,
    MaxQuantity,
    NoReferencePrice,
    PriceCollar,
    MaxNotional,
    RepeatedOrder,
    Throttle,
    PositionLimit,
    CreditLimit,
    UnknownOrder,
    NotModifiable,
};

inline const char* toString(RejectReason r) {
    switch (r) {
        case RejectReason::None: return "accepted";
        case RejectReason::KillSwitch: return "kill switch";
        case RejectReason::DuplicateClOrdId: return "duplicate ClOrdID";
        case RejectReason::RestrictedSymbol: return "restricted symbol";
        case RejectReason::InvalidOrder: return "invalid order";
        case RejectReason::MaxQuantity: return "max order quantity";
        case RejectReason::NoReferencePrice: return "no reference price";
        case RejectReason::PriceCollar: return "price collar";
        case RejectReason::MaxNotional: return "max notional";
        case RejectReason::RepeatedOrder: return "repeated identical order";
        case RejectReason::Throttle: return "message throttle";
        case RejectReason::PositionLimit: return "position limit";
        case RejectReason::CreditLimit: return "credit limit";
        case RejectReason::UnknownOrder: return "unknown order";
        case RejectReason::NotModifiable: return "order not modifiable";
    }
    return "?";
}

struct RiskLimits {
    std::int64_t maxOrderQty = 0;
    std::int64_t maxOrderNotionalCents = 0;
    std::int64_t priceCollarBps = 0;           // reject buys above ref*(1+c), sells below ref*(1-c)
    std::int64_t maxAbsPosition = 0;           // per symbol, worst case including open orders
    std::int64_t creditLimitCents = 0;         // gross: |positions| at reference + open order notional
    std::size_t maxMessagesPerWindow = 0;      // new and replace messages per rolling window
    std::uint64_t throttleWindowNs = 0;
    std::uint64_t repeatWindowNs = 0;          // identical symbol/side/qty/price inside this window
};

struct NewOrder {
    std::string clOrdId;  // tag 11
    std::string symbol;   // tag 55
    Side side;            // tag 54
    std::int64_t qty;     // tag 38
    std::int64_t priceCents;  // tag 44, limit orders only in this model
};

struct ExecReport {
    std::string execId;       // tag 17, unique per report
    std::string clOrdId;      // tag 11
    std::string origClOrdId;  // tag 41, on cancel and replace reports
    ExecType execType;        // tag 150
    OrdStatus ordStatus;      // tag 39 as the venue reports it
    std::int64_t lastQty = 0;     // tag 32
    std::int64_t lastPxCents = 0; // tag 31
    std::int64_t leavesQty = 0;   // tag 151
    std::int64_t cumQty = 0;      // tag 14
};

// Ignored: a late or repeated answer that the ledger explains; it is counted and changes nothing.
enum class ApplyResult { Applied, Duplicate, Ignored, UnknownOrder, IllegalTransition, Inconsistent };

inline const char* toString(ApplyResult r) {
    switch (r) {
        case ApplyResult::Applied: return "applied";
        case ApplyResult::Duplicate: return "duplicate ignored";
        case ApplyResult::Ignored: return "late, ignored";
        case ApplyResult::UnknownOrder: return "unknown order";
        case ApplyResult::IllegalTransition: return "illegal transition";
        case ApplyResult::Inconsistent: return "inconsistent quantities";
    }
    return "?";
}

enum class RequestKind : char { New, Cancel, Replace };
enum class RequestState : char { InFlight, Implied, Accepted, Rejected, Moot };

// One ClOrdID we sent for an order. Replace requests carry their terms.
struct Request {
    RequestKind kind;
    RequestState state = RequestState::InFlight;
    std::string origClOrdId;  // tag 41: the ClOrdID it was sent against (empty for the new order)
    std::int64_t qty = 0;
    std::int64_t priceCents = 0;
};

struct Order {
    std::string key;  // ClOrdID of the original NewOrderSingle
    std::string currentClOrdId;
    std::string symbol;
    Side side;
    std::int64_t orderQty;
    std::int64_t priceCents;
    std::int64_t cumQty = 0;
    std::int64_t leavesQty;
    std::int64_t fillNotionalCents = 0;  // sum of lastQty * lastPx, for AvgPx (tag 6)
    // The order's own state, ignoring requests in flight: PendingNew, New, PartiallyFilled, or one
    // of the terminal states. status is derived from it and the ledger (see RiskGateway::refresh).
    OrdStatus base = OrdStatus::PendingNew;
    OrdStatus status = OrdStatus::PendingNew;
    std::map<std::string, Request> ledger;  // every ClOrdID sent for this order

    const Request* inFlight(RequestKind kind) const {
        for (const auto& [clOrdId, r] : ledger)
            if (r.kind == kind && r.state == RequestState::InFlight) return &r;
        return nullptr;
    }
    bool replacePending() const { return inFlight(RequestKind::Replace) != nullptr; }
    // OrigClOrdID (tag 41) for the next request on this order: the last ClOrdID the venue has not
    // rejected. That is the replace in flight when there is one (FIX 4.4 Appendix D, D.2.a, "on an
    // optimistic basis"), otherwise the last accepted ClOrdID.
    const std::string& lastNonRejectedClOrdId() const {
        for (const auto& [clOrdId, r] : ledger)
            if (r.kind == RequestKind::Replace && r.state == RequestState::InFlight) return clOrdId;
        return currentClOrdId;
    }
    bool cancelPending() const { return inFlight(RequestKind::Cancel) != nullptr; }

    double avgPx() const { return cumQty == 0 ? 0.0 : static_cast<double>(fillNotionalCents) / static_cast<double>(cumQty) / 100.0; }
    // Shares that could still execute: the larger of old and new leaves while a replace is in flight.
    // A Filled order has no leaves of its own, but a replace in flight that raises its quantity
    // would re-open it, so that quantity counts until the venue answers.
    std::int64_t worstCaseLeaves() const {
        if (isEnded(base)) return 0;
        const Request* r = inFlight(RequestKind::Replace);
        return r != nullptr ? std::max(leavesQty, r->qty - cumQty) : leavesQty;
    }
    bool canStillExecute() const { return worstCaseLeaves() > 0; }
    std::int64_t worstCasePriceCents() const {
        const Request* r = inFlight(RequestKind::Replace);
        return r != nullptr ? std::max(priceCents, r->priceCents) : priceCents;
    }
};

// ---- the order lifecycle as one table -------------------------------------------------------------
// Inbound message kinds: ExecType values of 35=8, plus the order cancel reject 35=9.
enum class Event : char { PendingNewAck, NewAck, OrderRejected, Fill, PendingCancelAck, PendingReplaceAck, Ended, Replaced, CancelReject };
// The order's phase, from its base status. Any matches every phase in a table row.
enum class Phase : char { Any, Unacked, Live, Filled, Ended };
// The ledger state of the request the message names. Any matches every request of the order.
enum class Ref : char {
    Any,
    NewInFlight,
    NewImplied,
    NewAccepted,
    NewRejected,
    NewMoot,
    CancelInFlight,
    CancelAccepted,
    ReplaceInFlight,
    ReplaceAccepted,
    RequestRejected,
    RequestMoot,
};
enum class Action : char {
    Confirm,         // a pending ack: its own pending OrdStatus (or Pending Cancel); reconcile only
    Ack,             // the new order is accepted
    RejectOrder,     // the venue refused the new order: it ends, requests in flight become moot
    Fill,            // book the fill; a fill before the ack is an implicit ack
    EndSolicited,    // our cancel is accepted: the order ends, other requests in flight become moot
    EndUnsolicited,  // the venue ended the order itself (IOC remainder, expiry, venue cancel); before the ack it is an implicit ack
    ApplyReplace,    // the replace is accepted: new terms, new current ClOrdID; on a Filled order it re-opens it
    RejectRequest,   // the venue refused the cancel or replace: the order is as if it was never sent
    LateAck,         // an ack overtaken by fills: it must describe the order as first entered
    Ignore,          // a late or repeated answer to a request that is already moot or rejected
};
struct Transition {
    Event event;
    Phase phase;
    Ref ref;
    bool namesCurrent;  // the message must name the order's current ClOrdID
    Action action;
};
// First matching row wins; no matching row is a reconciliation failure.
inline constexpr Transition kTransitions[] = {
    {Event::PendingNewAck, Phase::Unacked, Ref::NewInFlight, false, Action::Confirm},
    {Event::PendingNewAck, Phase::Any, Ref::NewImplied, false, Action::LateAck},
    {Event::PendingNewAck, Phase::Any, Ref::NewMoot, false, Action::Ignore},
    {Event::NewAck, Phase::Unacked, Ref::NewInFlight, false, Action::Ack},
    {Event::NewAck, Phase::Any, Ref::NewImplied, false, Action::LateAck},
    {Event::NewAck, Phase::Any, Ref::NewMoot, false, Action::Ignore},
    {Event::OrderRejected, Phase::Unacked, Ref::NewInFlight, false, Action::RejectOrder},
    {Event::Fill, Phase::Unacked, Ref::Any, true, Action::Fill},
    {Event::Fill, Phase::Live, Ref::Any, true, Action::Fill},
    {Event::PendingCancelAck, Phase::Any, Ref::CancelInFlight, false, Action::Confirm},
    {Event::PendingReplaceAck, Phase::Any, Ref::ReplaceInFlight, false, Action::Confirm},
    {Event::Ended, Phase::Unacked, Ref::CancelInFlight, false, Action::EndSolicited},
    {Event::Ended, Phase::Live, Ref::CancelInFlight, false, Action::EndSolicited},
    {Event::Ended, Phase::Unacked, Ref::NewInFlight, true, Action::EndUnsolicited},
    {Event::Ended, Phase::Live, Ref::NewAccepted, true, Action::EndUnsolicited},
    {Event::Ended, Phase::Live, Ref::NewImplied, true, Action::EndUnsolicited},
    {Event::Ended, Phase::Live, Ref::ReplaceAccepted, true, Action::EndUnsolicited},
    {Event::Replaced, Phase::Live, Ref::ReplaceInFlight, false, Action::ApplyReplace},
    {Event::Replaced, Phase::Filled, Ref::ReplaceInFlight, false, Action::ApplyReplace},
    {Event::CancelReject, Phase::Any, Ref::CancelInFlight, false, Action::RejectRequest},
    {Event::CancelReject, Phase::Any, Ref::ReplaceInFlight, false, Action::RejectRequest},
    {Event::CancelReject, Phase::Any, Ref::RequestRejected, false, Action::Ignore},
    {Event::CancelReject, Phase::Any, Ref::RequestMoot, false, Action::Ignore},
};

inline Phase phaseOf(OrdStatus base) {
    switch (base) {
        case OrdStatus::PendingNew: return Phase::Unacked;
        case OrdStatus::New:
        case OrdStatus::PartiallyFilled: return Phase::Live;
        case OrdStatus::Filled: return Phase::Filled;
        default: return Phase::Ended;
    }
}

inline Ref refOf(const Request& r) {
    switch (r.kind) {
        case RequestKind::New:
            switch (r.state) {
                case RequestState::InFlight: return Ref::NewInFlight;
                case RequestState::Implied: return Ref::NewImplied;
                case RequestState::Accepted: return Ref::NewAccepted;
                case RequestState::Rejected: return Ref::NewRejected;
                case RequestState::Moot: return Ref::NewMoot;
            }
            break;
        case RequestKind::Cancel:
        case RequestKind::Replace: {
            const bool cancel = r.kind == RequestKind::Cancel;
            switch (r.state) {
                case RequestState::InFlight: return cancel ? Ref::CancelInFlight : Ref::ReplaceInFlight;
                case RequestState::Accepted: return cancel ? Ref::CancelAccepted : Ref::ReplaceAccepted;
                case RequestState::Rejected: return Ref::RequestRejected;
                case RequestState::Moot:
                case RequestState::Implied: return Ref::RequestMoot;
            }
            break;
        }
    }
    return Ref::NewRejected;  // unreachable; a value no permissive row accepts
}

inline constexpr std::size_t kTransitionCount = std::size(kTransitions);

// Index of the first matching row, or kTransitionCount when none matches.
inline std::size_t findTransition(Event e, Phase p, Ref r, bool namesCurrent) {
    for (std::size_t i = 0; i < kTransitionCount; ++i) {
        const Transition& t = kTransitions[i];
        if (t.event == e && (t.phase == Phase::Any || t.phase == p) && (t.ref == Ref::Any || t.ref == r) && (!t.namesCurrent || namesCurrent))
            return i;
    }
    return kTransitionCount;
}

// Prices above this are rejected as invalid; it also keeps price * 10000 inside int64.
inline constexpr std::int64_t kMaxPriceCents = std::int64_t{1} << 40;

// Saturating int64 arithmetic for risk aggregates: a result past either end clamps to that end.
inline std::int64_t satAdd(std::int64_t a, std::int64_t b) {
    std::int64_t r;
    if (!__builtin_add_overflow(a, b, &r)) return r;
    return b > 0 ? std::numeric_limits<std::int64_t>::max() : std::numeric_limits<std::int64_t>::min();
}
inline std::int64_t satSub(std::int64_t a, std::int64_t b) {
    std::int64_t r;
    if (!__builtin_sub_overflow(a, b, &r)) return r;
    return b < 0 ? std::numeric_limits<std::int64_t>::max() : std::numeric_limits<std::int64_t>::min();
}
inline std::int64_t satMul(std::int64_t a, std::int64_t b) {
    std::int64_t r;
    if (!__builtin_mul_overflow(a, b, &r)) return r;
    return (a < 0) != (b < 0) ? std::numeric_limits<std::int64_t>::min() : std::numeric_limits<std::int64_t>::max();
}

class RiskGateway {
public:
    explicit RiskGateway(RiskLimits limits) : limits_(limits) {}

    // An invalid reference (not in (0, kMaxPriceCents]) is rejected and counted, and the symbol keeps
    // its last valid one; a symbol that never had a valid reference fails every check closed.
    bool setReferencePrice(const std::string& symbol, std::int64_t cents) {
        if (cents <= 0 || cents > kMaxPriceCents) {
            ++invalidReferencePrices_;
            return false;
        }
        referencePx_[symbol] = cents;
        return true;
    }
    std::uint64_t invalidReferencePrices() const { return invalidReferencePrices_; }
    void restrict(const std::string& symbol) { restricted_.insert(symbol); }
    // Positions carried in from clearing before the session; they count against every limit.
    void setStartOfDayPosition(const std::string& symbol, std::int64_t qty) { position_[symbol] = qty; }

    // ---- outbound: new order ------------------------------------------------------------------
    RejectReason submit(const NewOrder& o, std::uint64_t nowNs) {
        const RejectReason r = checkNew(o, nowNs);
        seenClOrdIds_.insert(o.clOrdId);  // a rejected id is still burned: never reuse it
        if (r != RejectReason::None) return r;
        Order ord{o.clOrdId, o.clOrdId, o.symbol, o.side, o.qty, o.priceCents, 0, o.qty, 0, OrdStatus::PendingNew, OrdStatus::PendingNew, {}};
        ord.ledger.emplace(o.clOrdId, Request{RequestKind::New, RequestState::InFlight, {}, o.qty, o.priceCents});
        orders_.emplace(o.clOrdId, std::move(ord));
        alias_[o.clOrdId] = o.clOrdId;
        recordMessage(nowNs);
        recentOrders_.push_back({nowNs, o.symbol, o.side, o.qty, o.priceCents});
        return RejectReason::None;
    }

    // ---- outbound: cancel (never throttled, allowed under the kill switch: it reduces risk) -----
    // Also allowed while a replace is in flight, so the kill switch can cancel every order that
    // could still execute, including a Filled one that a replace in flight might re-open.
    RejectReason requestCancel(const std::string& key, const std::string& cancelClOrdId) {
        Order* o = find(key);
        if (o == nullptr) return RejectReason::UnknownOrder;
        if (!o->canStillExecute() || o->cancelPending()) return RejectReason::NotModifiable;
        if (!seenClOrdIds_.insert(cancelClOrdId).second) return RejectReason::DuplicateClOrdId;
        alias_[cancelClOrdId] = o->key;
        o->ledger.emplace(cancelClOrdId, Request{RequestKind::Cancel, RequestState::InFlight, o->lastNonRejectedClOrdId(), 0, 0});
        refresh(*o);
        return RejectReason::None;
    }

    // ---- outbound: cancel/replace, risk-checked on the worst case of old and new terms ---------
    RejectReason requestReplace(const std::string& key, const std::string& newClOrdId, std::int64_t newQty,
                                std::int64_t newPriceCents, std::uint64_t nowNs) {
        if (killed_) return RejectReason::KillSwitch;
        Order* o = find(key);
        if (o == nullptr) return RejectReason::UnknownOrder;
        // A Filled order may be replaced, but only upwards (the next check): that re-opens it.
        if (isEnded(o->base) || o->cancelPending() || o->replacePending()) return RejectReason::NotModifiable;
        if (seenClOrdIds_.count(newClOrdId) != 0) return RejectReason::DuplicateClOrdId;
        if (newQty <= o->cumQty) return RejectReason::InvalidOrder;  // cannot replace to or below what already filled
        const NewOrder probe{newClOrdId, o->symbol, o->side, newQty, newPriceCents};
        RejectReason r = staticChecks(probe);
        if (r == RejectReason::None && !throttleAllows(nowNs)) r = RejectReason::Throttle;
        if (r == RejectReason::None) {
            // While the replace is in flight either the old or the new terms can execute, so the
            // order's exposure becomes max(old leaves, new leaves) at max(old price, new price).
            const std::int64_t newLeaves = newQty - o->cumQty;
            const std::int64_t extraQty = std::max<std::int64_t>(0, newLeaves - o->leavesQty);
            // That product can pass int64 although each order's own notional fits. It is refused
            // here: netting the present notional off a saturated value would make the increase
            // look exactly as large as the credit that is left.
            std::int64_t worstNotional = 0;
            if (__builtin_mul_overflow(std::max(o->leavesQty, newLeaves), std::max(o->priceCents, newPriceCents), &worstNotional)) {
                r = RejectReason::CreditLimit;
            } else {
                r = exposureChecks(o->symbol, o->side, extraQty, worstNotional - o->leavesQty * o->priceCents);
            }
        }
        seenClOrdIds_.insert(newClOrdId);
        if (r != RejectReason::None) return r;
        alias_[newClOrdId] = o->key;
        o->ledger.emplace(newClOrdId, Request{RequestKind::Replace, RequestState::InFlight, o->currentClOrdId, newQty, newPriceCents});
        refresh(*o);
        recordMessage(nowNs);
        return RejectReason::None;
    }

    // ---- inbound: execution report (35=8) --------------------------------------------------------
    ApplyResult onExecutionReport(const ExecReport& er) {
        if (!seenExecIds_.insert(er.execId).second) return ApplyResult::Duplicate;  // idempotent
        Order* o = find(er.clOrdId);
        if (o == nullptr && !er.origClOrdId.empty()) o = find(er.origClOrdId);
        if (o == nullptr) {
            seenExecIds_.erase(er.execId);
            engageKillSwitch("execution report for an unknown order");
            return ApplyResult::UnknownOrder;
        }
        // OrigClOrdID, when present, must belong to the same order as ClOrdID.
        const bool sameChain = er.origClOrdId.empty() || find(er.origClOrdId) == o;
        const auto ev = eventOf(er.execType);
        const ApplyResult r = ev && sameChain ? apply(*o, *ev, er.clOrdId, &er) : ApplyResult::IllegalTransition;
        if (r == ApplyResult::IllegalTransition || r == ApplyResult::Inconsistent) {
            seenExecIds_.erase(er.execId);  // a refused report leaves no trace: resent, it is refused again
            engageKillSwitch("execution report does not reconcile with the order book");
        }
        return r;
    }

    // ---- inbound: order cancel reject (35=9), naming the cancel or replace request it refuses ----
    ApplyResult onCancelReject(const std::string& requestClOrdId) {
        Order* o = find(requestClOrdId);
        if (o == nullptr) {
            engageKillSwitch("cancel reject for an unknown order");
            return ApplyResult::UnknownOrder;
        }
        const ApplyResult r = apply(*o, Event::CancelReject, requestClOrdId, nullptr);
        if (r == ApplyResult::IllegalTransition) engageKillSwitch("cancel reject does not match a request in flight");
        return r;
    }

    // ---- kill switch: block new risk, return the cancels to send --------------------------------
    // The list names every order that could still execute and has no cancel in flight, each by
    // the OrigClOrdID its cancel must carry: the last ClOrdID the venue has not rejected (the
    // replace in flight if there is one, otherwise the last accepted ClOrdID, never simply the
    // first). Call it again after later messages (it keeps the first reason): an order whose
    // earlier cancel the venue rejected is listed again.
    std::vector<std::string> engageKillSwitch(const std::string& reason) {
        if (!killed_) {
            killed_ = true;
            killReason_ = reason;
        }
        std::vector<std::string> toCancel;
        for (const auto& [key, ord] : orders_) {
            if (ord.canStillExecute() && !ord.cancelPending()) toCancel.push_back(ord.lastNonRejectedClOrdId());
        }
        return toCancel;
    }
    // Re-arming is a deliberate human action, never automatic.
    void resetKillSwitch() {
        killed_ = false;
        killReason_.clear();
    }

    bool killed() const { return killed_; }
    const std::string& killReason() const { return killReason_; }
    std::uint64_t ignoredResponses() const { return ignoredResponses_; }
    std::uint64_t implicitAcks() const { return implicitAcks_; }
    // How often each row of kTransitions has fired, in table order.
    const std::array<std::uint64_t, kTransitionCount>& transitionHits() const { return transitionHits_; }
    const Order* order(const std::string& anyClOrdId) const {
        const auto a = alias_.find(anyClOrdId);
        if (a == alias_.end()) return nullptr;
        const auto it = orders_.find(a->second);
        return it == orders_.end() ? nullptr : &it->second;
    }
    std::int64_t position(const std::string& symbol) const {
        const auto it = position_.find(symbol);
        return it == position_.end() ? 0 : it->second;
    }
    std::int64_t openQty(const std::string& symbol, Side side) const {
        std::int64_t q = 0;
        for (const auto& [key, ord] : orders_)
            if (ord.symbol == symbol && ord.side == side) q = satAdd(q, ord.worstCaseLeaves());
        return q;
    }
    // Gross exposure the credit limit is measured against. A held symbol that never had a valid
    // reference cannot be valued, and a sum past int64 cannot be represented: both are reported as
    // kUnvaluedExposure (fail closed).
    std::int64_t grossExposureCents() const {
        std::int64_t e = 0;
        for (const auto& [sym, pos] : position_) {
            if (pos == 0) continue;
            const auto ref = referencePx_.find(sym);
            if (ref == referencePx_.end()) return kUnvaluedExposure;
            e = satAdd(e, satMul(pos < 0 ? satSub(0, pos) : pos, ref->second));
        }
        for (const auto& [key, ord] : orders_) e = satAdd(e, satMul(ord.worstCaseLeaves(), ord.worstCasePriceCents()));
        return e;
    }
    static constexpr std::int64_t kUnvaluedExposure = std::numeric_limits<std::int64_t>::max();

private:
    struct Recent {
        std::uint64_t t;
        std::string symbol;
        Side side;
        std::int64_t qty;
        std::int64_t px;
    };

    Order* find(const std::string& anyClOrdId) {
        const auto a = alias_.find(anyClOrdId);
        if (a == alias_.end()) return nullptr;
        const auto it = orders_.find(a->second);
        return it == orders_.end() ? nullptr : &it->second;
    }

    // OrdStatus from the base status and the ledger: an order that has not ended reports Pending
    // Cancel or Pending Replace while one is in flight, even over Filled (FIX precedence).
    static void refresh(Order& o) {
        if (isTerminal(o.base) && o.base != OrdStatus::Filled) {
            o.status = o.base;
        } else if (o.cancelPending()) {
            o.status = OrdStatus::PendingCancel;
        } else if (o.replacePending()) {
            o.status = OrdStatus::PendingReplace;
        } else {
            o.status = o.base;
        }
    }

    // Order-by-order checks that need no portfolio state.
    RejectReason staticChecks(const NewOrder& o) const {
        if (restricted_.count(o.symbol) != 0) return RejectReason::RestrictedSymbol;
        if (o.qty <= 0 || o.priceCents <= 0 || o.priceCents > kMaxPriceCents) return RejectReason::InvalidOrder;
        if (o.qty > limits_.maxOrderQty) return RejectReason::MaxQuantity;
        const auto ref = referencePx_.find(o.symbol);
        if (ref == referencePx_.end()) return RejectReason::NoReferencePrice;  // fail closed
        // Integer collar: price * 10000 vs ref * (10000 +- bps); kMaxPriceCents keeps both products in range.
        if (o.side == Side::Buy && o.priceCents * 10000 > satMul(ref->second, satAdd(10000, limits_.priceCollarBps))) return RejectReason::PriceCollar;
        if (o.side == Side::Sell && o.priceCents * 10000 < satMul(ref->second, satSub(10000, limits_.priceCollarBps))) return RejectReason::PriceCollar;
        if (o.priceCents > std::numeric_limits<std::int64_t>::max() / o.qty) return RejectReason::MaxNotional;
        if (o.qty * o.priceCents > limits_.maxOrderNotionalCents) return RejectReason::MaxNotional;
        return RejectReason::None;
    }

    // Portfolio checks: worst-case position and gross credit, both counting open orders.
    RejectReason exposureChecks(const std::string& symbol, Side side, std::int64_t addQty, std::int64_t addNotionalCents) const {
        const std::int64_t pos = position(symbol);
        if (side == Side::Buy && satAdd(satAdd(pos, openQty(symbol, Side::Buy)), addQty) > limits_.maxAbsPosition) return RejectReason::PositionLimit;
        if (side == Side::Sell && satSub(satSub(pos, openQty(symbol, Side::Sell)), addQty) < -limits_.maxAbsPosition) return RejectReason::PositionLimit;
        const std::int64_t gross = grossExposureCents();
        if (gross == kUnvaluedExposure) return RejectReason::CreditLimit;  // unvalued or unrepresentable: fail closed whatever the limit
        if (gross > limits_.creditLimitCents || addNotionalCents > limits_.creditLimitCents - gross) return RejectReason::CreditLimit;
        return RejectReason::None;
    }

    bool throttleAllows(std::uint64_t nowNs) {
        // Expire only entries that are really older than the window: a clock that steps backwards
        // must not wrap the unsigned difference and empty the window (that would fail open).
        while (!sent_.empty() && nowNs >= sent_.front() && nowNs - sent_.front() >= limits_.throttleWindowNs) sent_.pop_front();
        return sent_.size() < limits_.maxMessagesPerWindow;
    }
    void recordMessage(std::uint64_t nowNs) { sent_.push_back(nowNs); }

    bool isRepeat(const NewOrder& o, std::uint64_t nowNs) {
        while (!recentOrders_.empty() && nowNs >= recentOrders_.front().t && nowNs - recentOrders_.front().t >= limits_.repeatWindowNs)
            recentOrders_.pop_front();
        for (const Recent& r : recentOrders_)
            if (r.symbol == o.symbol && r.side == o.side && r.qty == o.qty && r.px == o.priceCents) return true;
        return false;
    }

    RejectReason checkNew(const NewOrder& o, std::uint64_t nowNs) {
        if (killed_) return RejectReason::KillSwitch;
        if (seenClOrdIds_.count(o.clOrdId) != 0) return RejectReason::DuplicateClOrdId;
        if (const RejectReason r = staticChecks(o); r != RejectReason::None) return r;
        if (isRepeat(o, nowNs)) return RejectReason::RepeatedOrder;
        if (const RejectReason r = exposureChecks(o.symbol, o.side, o.qty, o.qty * o.priceCents); r != RejectReason::None) return r;
        // Throttle last: only orders that would otherwise go out are counted against the rate.
        if (!throttleAllows(nowNs)) return RejectReason::Throttle;
        return RejectReason::None;
    }

    static std::optional<Event> eventOf(ExecType t) {
        switch (t) {
            case ExecType::PendingNew: return Event::PendingNewAck;
            case ExecType::New: return Event::NewAck;
            case ExecType::Rejected: return Event::OrderRejected;
            case ExecType::Trade: return Event::Fill;
            case ExecType::PendingCancel: return Event::PendingCancelAck;
            case ExecType::PendingReplace: return Event::PendingReplaceAck;
            case ExecType::Canceled:
            case ExecType::Expired: return Event::Ended;
            case ExecType::Replaced: return Event::Replaced;
        }
        return std::nullopt;
    }

    // A fill or an unsolicited end before the New ack acknowledges the order implicitly.
    // Returns true when this message is that implicit ack.
    static bool impliedAck(Order& o) {
        Request& created = o.ledger.at(o.key);
        if (created.state != RequestState::InFlight) return false;
        created.state = RequestState::Implied;
        return true;
    }

    // OrdStatus (tag 39) a pending ack must carry: the pending state its ExecType announces
    // (Action::Confirm also admits Pending Cancel while our cancel is in flight).
    static OrdStatus pendingStatusOf(Event ev) {
        return ev == Event::PendingNewAck ? OrdStatus::PendingNew : ev == Event::PendingCancelAck ? OrdStatus::PendingCancel : OrdStatus::PendingReplace;
    }

    // An answer to our cancel or replace names in OrigClOrdID (tag 41) the ClOrdID the venue last
    // accepted for the order, which is our currentClOrdId: reports arrive in order, so we have
    // applied every replace the venue accepted before it sent this one. That is deliberately not
    // the request's own outbound OrigClOrdID. A cancel chained behind a replace in flight is sent
    // naming that replace (optimistically); the venue answers it against the replace if it
    // accepted it, and against the older ClOrdID if it rejected it.
    static bool lineageOk(const Order& o, Event ev, Action action, const ExecReport& er) {
        const bool answersRequest = action == Action::EndSolicited || action == Action::ApplyReplace ||
                                    (action == Action::Confirm && ev != Event::PendingNewAck);
        return !answersRequest || er.origClOrdId == o.currentClOrdId;
    }

    static void mootInFlight(Order& o) {
        for (auto& [id, r] : o.ledger)
            if (r.state == RequestState::InFlight) r.state = RequestState::Moot;
    }

    // Classifies the message by phase and by the named request, looks up the table and runs the
    // row's action on a copy of the order. The copy replaces the order, and the position and the
    // counters move, only if the result reconciles with the report: a message that is refused
    // leaves the book exactly as it was. er is the execution report (null for a cancel reject).
    ApplyResult apply(Order& o, Event ev, const std::string& named, const ExecReport* er) {
        if (o.ledger.find(named) == o.ledger.end()) return ApplyResult::IllegalTransition;
        const std::size_t row = findTransition(ev, phaseOf(o.base), refOf(o.ledger.at(named)), named == o.currentClOrdId);
        if (row == kTransitionCount) return ApplyResult::IllegalTransition;
        const Action action = kTransitions[row].action;
        if (er == nullptr && action != Action::RejectRequest && action != Action::Ignore) return ApplyResult::IllegalTransition;
        if (er != nullptr && !lineageOk(o, ev, action, *er)) return ApplyResult::IllegalTransition;

        Order next = o;
        Request& req = next.ledger.at(named);
        std::int64_t newPosition = position(o.symbol);
        bool positionChanged = false;
        bool implicitAck = false;
        ApplyResult result = ApplyResult::Applied;
        switch (action) {
            case Action::Ignore:
                result = ApplyResult::Ignored;
                break;
            case Action::LateAck:
                // It describes the order as first entered, before the fills that overtook it: CumQty
                // no more than ours and no more than the original order quantity, and LeavesQty the
                // rest of that quantity, so neither field can be negative or pass the order (req is
                // the new-order request; a replace may have raised the order and our CumQty since).
                result = er->ordStatus == (ev == Event::NewAck ? OrdStatus::New : OrdStatus::PendingNew) && er->lastQty == 0 && er->cumQty >= 0 &&
                                 er->cumQty <= std::min(o.cumQty, req.qty) && er->leavesQty == req.qty - er->cumQty
                             ? ApplyResult::Ignored
                             : ApplyResult::Inconsistent;
                break;
            case Action::RejectRequest:
                req.state = RequestState::Rejected;
                break;
            case Action::Confirm:
                // Checked here because reconcile() below also admits the base status, for reports
                // that crossed our request on the wire; a pending ack is not one of those.
                if (er->ordStatus != pendingStatusOf(ev) && !(next.cancelPending() && er->ordStatus == OrdStatus::PendingCancel))
                    result = ApplyResult::Inconsistent;
                break;
            case Action::Ack:
                req.state = RequestState::Accepted;
                next.base = OrdStatus::New;
                break;
            case Action::RejectOrder:
                req.state = RequestState::Rejected;
                mootInFlight(next);
                next.base = OrdStatus::Rejected;
                next.leavesQty = 0;
                break;
            case Action::Fill: {
                std::int64_t fillNotional = 0;
                if (er->lastQty <= 0 || er->lastQty > o.leavesQty ||  // overfill
                    er->lastPxCents <= 0 || er->lastPxCents > kMaxPriceCents ||
                    __builtin_mul_overflow(er->lastQty, er->lastPxCents, &fillNotional) ||
                    __builtin_add_overflow(o.fillNotionalCents, fillNotional, &next.fillNotionalCents) ||
                    __builtin_add_overflow(newPosition, o.side == Side::Buy ? er->lastQty : -er->lastQty, &newPosition)) {
                    result = ApplyResult::Inconsistent;
                    break;
                }
                positionChanged = true;
                implicitAck = impliedAck(next);
                next.cumQty += er->lastQty;
                next.leavesQty -= er->lastQty;
                next.base = next.leavesQty == 0 ? OrdStatus::Filled : OrdStatus::PartiallyFilled;
                break;
            }
            case Action::EndSolicited:
                // Our cancel can only be answered with Canceled; Expired naming it is not an answer.
                if (er->execType != ExecType::Canceled) {
                    result = ApplyResult::Inconsistent;
                    break;
                }
                req.state = RequestState::Accepted;
                mootInFlight(next);
                next.base = OrdStatus::Canceled;
                next.leavesQty = 0;
                break;
            case Action::EndUnsolicited:
                implicitAck = impliedAck(next);
                mootInFlight(next);
                next.base = er->execType == ExecType::Canceled ? OrdStatus::Canceled : OrdStatus::Expired;
                next.leavesQty = 0;
                break;
            case Action::ApplyReplace:
                // Fills that crossed the replace may have used up the new quantity: the venue then
                // amends the order quantity to CumQty and reports Filled (Appendix D, C.3.b and C.3.c).
                // A replace above CumQty on a Filled order re-opens it as Partially filled (C.1.c).
                req.state = RequestState::Accepted;
                next.orderQty = std::max(req.qty, o.cumQty);
                next.priceCents = req.priceCents;
                next.leavesQty = next.orderQty - o.cumQty;
                next.currentClOrdId = named;
                next.base = next.leavesQty == 0 ? OrdStatus::Filled : o.cumQty > 0 ? OrdStatus::PartiallyFilled : OrdStatus::New;
                break;
        }
        if (result == ApplyResult::Applied) {
            refresh(next);
            if (er != nullptr) result = reconcile(next, *er);
        }
        if (result == ApplyResult::Inconsistent) return result;
        ++transitionHits_[row];
        if (result == ApplyResult::Ignored) {
            ++ignoredResponses_;
            return result;
        }
        if (implicitAck) ++implicitAcks_;
        if (positionChanged) position_[o.symbol] = newPosition;
        o = std::move(next);
        return result;
    }

    // Our book must agree with the venue's CumQty, LeavesQty and OrdStatus on every report.
    // While a cancel or replace is in flight the venue may report the pending status (it has seen
    // the request), Pending Replace (it has seen the replace but not a later cancel), or the base
    // status (the report crossed our request on the wire). Pending acks are held to their own
    // status, or Pending Cancel while a cancel is in flight, before this is reached (Action::Confirm).
    static ApplyResult reconcile(const Order& o, const ExecReport& er) {
        if (er.cumQty != o.cumQty || er.leavesQty != o.leavesQty) return ApplyResult::Inconsistent;
        if (!isTerminal(o.base) && o.cumQty + o.leavesQty != o.orderQty) return ApplyResult::Inconsistent;
        const bool statusOk = er.ordStatus == o.status || er.ordStatus == o.base || (o.replacePending() && er.ordStatus == OrdStatus::PendingReplace);
        return statusOk ? ApplyResult::Applied : ApplyResult::Inconsistent;
    }

    RiskLimits limits_;
    std::uint64_t invalidReferencePrices_ = 0;
    std::uint64_t ignoredResponses_ = 0;
    std::uint64_t implicitAcks_ = 0;
    std::array<std::uint64_t, kTransitionCount> transitionHits_{};
    bool killed_ = false;
    std::string killReason_;
    std::unordered_map<std::string, std::int64_t> referencePx_;
    std::unordered_set<std::string> restricted_;
    std::unordered_set<std::string> seenClOrdIds_;
    std::unordered_set<std::string> seenExecIds_;
    std::map<std::string, Order> orders_;  // ordered so kill-switch cancel lists are deterministic
    std::unordered_map<std::string, std::string> alias_;  // any ClOrdID in the chain -> original key
    std::map<std::string, std::int64_t> position_;
    std::deque<std::uint64_t> sent_;
    std::deque<Recent> recentOrders_;
};

}  // namespace oms
