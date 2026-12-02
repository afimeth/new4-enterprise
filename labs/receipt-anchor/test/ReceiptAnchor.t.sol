// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import "../src/ReceiptAnchor.sol";

// Minimal cheatcode interface; no external test library is vendored.
interface Vm {
    function prank(address) external;
    function startPrank(address) external;
    function stopPrank() external;
    function expectRevert(bytes calldata) external;
    function expectRevert(bytes4) external;
    function expectEmit(bool, bool, bool, bool) external;
    function roll(uint256) external;
    function warp(uint256) external;
    function assume(bool) external;
}

abstract contract Base {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    function eq(uint256 a, uint256 b, string memory m) internal pure { require(a == b, m); }
    function eq(bytes32 a, bytes32 b, string memory m) internal pure { require(a == b, m); }
}

contract ReceiptAnchorTest is Base {
    event Anchored(bytes32 indexed ns, uint64 indexed seq, bytes32 head, uint64 count, address publisher);

    ReceiptAnchor anchorC;
    bytes32 constant NS = keccak256("new4/demo-node");
    bytes32 constant NS2 = keccak256("new4/other-node");
    address constant PUB = address(0xA11CE);
    address constant PUB2 = address(0xB0B);
    address constant EVE = address(0xE7E);

    function setUp() public {
        anchorC = new ReceiptAnchor();
        anchorC.setPublisher(NS, PUB);
        anchorC.setPublisher(NS2, PUB2);
    }

    function test_AnchorStoresCheckpointAndEmits() public {
        vm.roll(100); vm.warp(1_700_000_000);
        vm.expectEmit(true, true, false, true);
        emit Anchored(NS, 1, bytes32(uint256(0xbeef)), 10, PUB);
        vm.prank(PUB);
        anchorC.anchor(NS, 1, bytes32(uint256(0xbeef)), 10);
        (bytes32 h, uint64 c, uint64 bn, uint64 ts) = anchorC.checkpoint(NS, 1);
        eq(h, bytes32(uint256(0xbeef)), "head");
        eq(c, 10, "count"); eq(bn, 100, "block"); eq(ts, 1_700_000_000, "time");
        eq(anchorC.latestSeq(NS), 1, "latest");
    }

    function test_WrongPublisherRejected() public {
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.NotPublisher.selector, NS, EVE));
        vm.prank(EVE);
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 1);
    }

    function test_PublisherOfOtherNamespaceRejected() public {
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.NotPublisher.selector, NS, PUB2));
        vm.prank(PUB2);
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 1);
    }

    function test_UnassignedNamespaceRejected() public {
        bytes32 ns3 = keccak256("new4/nobody");
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.NotPublisher.selector, ns3, PUB));
        vm.prank(PUB);
        anchorC.anchor(ns3, 1, bytes32(uint256(1)), 1);
    }

    function test_CannotOverwriteSameSeq() public {
        vm.startPrank(PUB);
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 5);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.BadSequence.selector, uint64(2), uint64(1)));
        anchorC.anchor(NS, 1, bytes32(uint256(2)), 6);
        vm.stopPrank();
        (bytes32 h,,,) = anchorC.checkpoint(NS, 1);
        eq(h, bytes32(uint256(1)), "checkpoint 1 unchanged");
    }

    function test_CannotSkipSeq() public {
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.BadSequence.selector, uint64(1), uint64(2)));
        vm.prank(PUB);
        anchorC.anchor(NS, 2, bytes32(uint256(1)), 5);
    }

    function test_SeqZeroRejected() public {
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.BadSequence.selector, uint64(1), uint64(0)));
        vm.prank(PUB);
        anchorC.anchor(NS, 0, bytes32(uint256(1)), 5);
    }

    function test_CountCannotGoBackwardsOrStay() public {
        vm.startPrank(PUB);
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 5);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.CountNotIncreasing.selector, uint64(5), uint64(4)));
        anchorC.anchor(NS, 2, bytes32(uint256(2)), 4);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.CountNotIncreasing.selector, uint64(5), uint64(5)));
        anchorC.anchor(NS, 2, bytes32(uint256(2)), 5);
        anchorC.anchor(NS, 2, bytes32(uint256(2)), 6);
        vm.stopPrank();
    }

    function test_ZeroCountAndZeroHeadRejected() public {
        vm.startPrank(PUB);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.CountNotIncreasing.selector, uint64(0), uint64(0)));
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 0);
        vm.expectRevert(ReceiptAnchor.ZeroHead.selector);
        anchorC.anchor(NS, 1, bytes32(0), 1);
        vm.stopPrank();
    }

    function test_OnlyAdminSetsPublisher() public {
        vm.expectRevert(ReceiptAnchor.NotAdmin.selector);
        vm.prank(EVE);
        anchorC.setPublisher(NS, EVE);
    }

    function test_RotationKeepsHistoryAndRevokesOldKey() public {
        vm.prank(PUB);
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 5);
        anchorC.setPublisher(NS, PUB2);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.NotPublisher.selector, NS, PUB));
        vm.prank(PUB);
        anchorC.anchor(NS, 2, bytes32(uint256(2)), 6);
        vm.prank(PUB2);
        anchorC.anchor(NS, 2, bytes32(uint256(2)), 6);
        (bytes32 h,,,) = anchorC.checkpoint(NS, 1);
        eq(h, bytes32(uint256(1)), "history kept");
    }

    function test_UnknownCheckpointReverts() public {
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.UnknownCheckpoint.selector, NS, uint64(1)));
        anchorC.checkpoint(NS, 1);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.UnknownCheckpoint.selector, NS, uint64(0)));
        anchorC.checkpoint(NS, 0);
    }

    function test_NamespacesAreIndependent() public {
        vm.prank(PUB);  anchorC.anchor(NS, 1, bytes32(uint256(1)), 5);
        vm.prank(PUB2); anchorC.anchor(NS2, 1, bytes32(uint256(9)), 1);
        eq(anchorC.latestSeq(NS), 1, "ns1"); eq(anchorC.latestSeq(NS2), 1, "ns2");
        (bytes32 h,,,) = anchorC.checkpoint(NS2, 1);
        eq(h, bytes32(uint256(9)), "ns2 head");
    }

    // ---- fuzz ----

    function testFuzz_AnySenderButPublisherRejected(address caller, bytes32 head, uint64 count) public {
        vm.assume(caller != PUB);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.NotPublisher.selector, NS, caller));
        vm.prank(caller);
        anchorC.anchor(NS, 1, head, count);
    }

    function testFuzz_OnlyNextSeqAccepted(uint64 seq) public {
        vm.startPrank(PUB);
        anchorC.anchor(NS, 1, bytes32(uint256(1)), 1);
        anchorC.anchor(NS, 2, bytes32(uint256(2)), 2);
        vm.assume(seq != 3);
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.BadSequence.selector, uint64(3), seq));
        anchorC.anchor(NS, seq, bytes32(uint256(3)), 3);
        vm.stopPrank();
    }

    function testFuzz_StoredCheckpointImmutable(bytes32 h1, uint64 c1, bytes32 h2, uint64 c2) public {
        vm.assume(h1 != 0 && c1 > 0);
        vm.startPrank(PUB);
        anchorC.anchor(NS, 1, h1, c1);
        // Every attempt to write seq 1 again fails, whatever the payload.
        vm.expectRevert(abi.encodeWithSelector(ReceiptAnchor.BadSequence.selector, uint64(2), uint64(1)));
        anchorC.anchor(NS, 1, h2, c2);
        vm.stopPrank();
        (bytes32 h, uint64 c,,) = anchorC.checkpoint(NS, 1);
        eq(h, h1, "head kept"); eq(c, c1, "count kept");
    }
}

/// Random actors (publisher, other publisher, outsider, admin) call anchor / setPublisher
/// with random arguments. The handler keeps a ghost copy of every accepted checkpoint.
contract Handler is Base {
    ReceiptAnchor public immutable a;
    address public immutable adminAddr;
    bytes32 public constant NS = keccak256("new4/demo-node");
    address[4] actors = [address(0xA11CE), address(0xB0B), address(0xE7E), address(0)];

    struct Ghost { bytes32 head; uint64 count; }
    mapping(uint64 => Ghost) public ghost;
    uint64 public ghostLatest;
    uint64 public maxSeqSeen;
    uint256 public accepted;
    uint256 public rejected;
    bool public unauthorizedWriteSucceeded;

    constructor(ReceiptAnchor a_) { a = a_; adminAddr = msg.sender; actors[3] = msg.sender; }

    function anchor(uint8 actorIdx, uint64 seq, bytes32 head, uint64 count) external {
        address who = actors[actorIdx % 4];
        // Bias towards plausible inputs so the campaign also makes progress.
        if (seq % 3 != 0) seq = ghostLatest + 1;
        if (count % 2 == 0) {
            uint256 next = uint256(ghostLatest == 0 ? 0 : ghost[ghostLatest].count) + (count % 7) + 1;
            if (next <= type(uint64).max) count = uint64(next);
        }
        bool isPub = who == a.publisherOf(NS);
        vm.prank(who);
        try a.anchor(NS, seq, head, count) {
            if (!isPub) unauthorizedWriteSucceeded = true;
            ghost[seq] = Ghost(head, count);
            ghostLatest = seq;
            accepted++;
        } catch {
            rejected++;
        }
        if (a.latestSeq(NS) > maxSeqSeen) maxSeqSeen = a.latestSeq(NS);
    }

    function rotate(uint8 actorIdx) external {
        vm.prank(adminAddr);
        a.setPublisher(NS, actors[actorIdx % 3]);
    }
}

contract ReceiptAnchorInvariant is Base {
    ReceiptAnchor a;
    Handler h;
    address[] targets;

    function setUp() public {
        a = new ReceiptAnchor();
        h = new Handler(a);
        a.setPublisher(h.NS(), address(0xA11CE));
        targets.push(address(h));
    }

    function targetContracts() public view returns (address[] memory) { return targets; }

    /// latestSeq never decreases (it always equals the highest value ever observed).
    function invariant_SeqNeverGoesBackwards() public view {
        require(a.latestSeq(h.NS()) == h.maxSeqSeen(), "seq went backwards");
        require(a.latestSeq(h.NS()) == h.ghostLatest(), "seq differs from ghost");
    }

    /// Every stored checkpoint equals what was accepted at the time: nothing is overwritten.
    function invariant_NoOverwrite() public view {
        uint64 n = a.latestSeq(h.NS());
        uint64 prev = 0;
        for (uint64 s = 1; s <= n; s++) {
            (bytes32 head, uint64 count,,) = a.checkpoint(h.NS(), s);
            (bytes32 gh, uint64 gc) = h.ghost(s);
            require(head == gh && count == gc, "checkpoint changed");
            require(count > prev, "count not strictly increasing");
            prev = count;
        }
    }

    /// Only the current publisher ever gets a write through.
    function invariant_OnlyPublisherWrites() public view {
        require(!h.unauthorizedWriteSucceeded(), "unauthorized write");
    }

    /// The handler catches every anchor revert, so "reverts: 0" in the campaign summary is true
    /// by construction and says nothing. This hook (run once at the end of each run) makes sure
    /// the campaign really exercised both paths: some anchors accepted and some rejected.
    function afterInvariant() public view {
        require(h.accepted() > 0, "campaign never anchored anything");
        require(h.rejected() > 0, "campaign never hit a rejection");
    }
}
