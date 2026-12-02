// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/// @title ReceiptAnchor
/// @notice Append-only checkpoints of hash-chained receipt logs.
/// A checkpoint says: "in namespace `ns`, after `count` receipts, the chain head was `head`".
/// Each namespace has exactly one publisher at a time, set by the admin. Checkpoints are
/// numbered 1, 2, 3, ... per namespace with no gaps; a stored checkpoint can never be changed.
/// @dev What this does NOT prove: that the receipts were authorized, correct, or complete
/// before they were anchored. It only lets a third party detect that a log was rewritten
/// after a checkpoint covering it was published.
contract ReceiptAnchor {
    struct Checkpoint {
        bytes32 head;      // hash of the receipt at index count-1 (the chain head)
        uint64 count;      // number of receipts covered by this checkpoint
        uint64 blockNumber;
        uint64 timestamp;
    }

    address public immutable admin;

    mapping(bytes32 ns => address) public publisherOf;
    mapping(bytes32 ns => uint64) public latestSeq;
    mapping(bytes32 ns => mapping(uint64 seq => Checkpoint)) private _checkpoints;

    event PublisherSet(bytes32 indexed ns, address indexed previous, address indexed publisher);
    event Anchored(bytes32 indexed ns, uint64 indexed seq, bytes32 head, uint64 count, address publisher);

    error NotAdmin();
    error NotPublisher(bytes32 ns, address caller);
    error BadSequence(uint64 expected, uint64 got);
    error CountNotIncreasing(uint64 previous, uint64 got);
    error ZeroHead();
    error UnknownCheckpoint(bytes32 ns, uint64 seq);

    constructor() {
        admin = msg.sender;
    }

    /// @notice Assign (or rotate, or revoke with address(0)) the publisher of a namespace.
    /// Rotation never touches stored checkpoints.
    function setPublisher(bytes32 ns, address publisher) external {
        if (msg.sender != admin) revert NotAdmin();
        emit PublisherSet(ns, publisherOf[ns], publisher);
        publisherOf[ns] = publisher;
    }

    /// @notice Append checkpoint `seq` for namespace `ns`.
    /// @param seq must be exactly latestSeq(ns) + 1 (no gaps, no rewrites, no going back)
    /// @param count must be strictly greater than the previous checkpoint's count
    function anchor(bytes32 ns, uint64 seq, bytes32 head, uint64 count) external {
        if (msg.sender != publisherOf[ns]) revert NotPublisher(ns, msg.sender);
        uint64 last = latestSeq[ns];
        if (seq != last + 1) revert BadSequence(last + 1, seq);
        if (head == bytes32(0)) revert ZeroHead();
        uint64 prevCount = last == 0 ? 0 : _checkpoints[ns][last].count;
        if (count <= prevCount) revert CountNotIncreasing(prevCount, count);

        _checkpoints[ns][seq] = Checkpoint(head, count, uint64(block.number), uint64(block.timestamp));
        latestSeq[ns] = seq;
        emit Anchored(ns, seq, head, count, msg.sender);
    }

    function checkpoint(bytes32 ns, uint64 seq)
        external
        view
        returns (bytes32 head, uint64 count, uint64 blockNumber, uint64 timestamp)
    {
        if (seq == 0 || seq > latestSeq[ns]) revert UnknownCheckpoint(ns, seq);
        Checkpoint memory c = _checkpoints[ns][seq];
        return (c.head, c.count, c.blockNumber, c.timestamp);
    }
}
