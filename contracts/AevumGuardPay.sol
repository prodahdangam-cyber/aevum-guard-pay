// SPDX-License-Identifier: MIT
// NOTE: Stored as .sol.txt inside workspace scratch/ due to sandbox extension policy.
// Rename to AevumGuardPay.sol before compiling in Remix / Foundry / Hardhat.
pragma solidity ^0.8.20;

/*
================================================================================
AevumGuardPay v2 — Policy-Guarded tUSD8 Invoice & Scoped Agent Payments
================================================================================
PURPOSE:
  Non-custodial payment guardrail for autonomous AI agents and B2B invoices on
  QDay Aevum Testnet (Chain ID 44005). Combines:
    1. Confirmation-of-Payee (CoP) handle-to-address registry
    2. Least-privilege scoped agent sessions (per-tx cap, total budget, TTL)
    3. Instant zero-cooldown revocation kill switch
    4. Idempotent tUSD8 settlement (6 decimals) with audit events

INVARIANTS ENFORCED:
  INV-1 (Budget Conservation):
    sessions[payer][agent].spent <= totalBudget at all times; remainingBudget()
    returns 0 when inactive, expired, or exhausted.
  INV-2 (Per-Tx & Expiry Enforcement):
    agentPayInvoice reverts if !active, block.timestamp > expiresAt,
    amount > maxPerTx, or spent + amount > totalBudget.
  INV-3 (Instant Revocation):
    revokeAgentSession(agent) disables spending immediately (zero cooldown).
  INV-4 (Idempotent Settlement):
    settledInvoices[payer][invoiceId] prevents duplicate payment on retries.
  INV-5 (Confirmation-of-Payee Integrity):
    When expectedPayeeHandleHash != 0, settlement requires active handle owned
    by payee; verifyPayee suppresses displayName when not confirmed.
  INV-6 (Payee Anti-Hijack & Reverse-Lookup Consistency):
    Only handle owner may update/deactivate; deactivatePayee clears reverse map.
  INV-7 (6-Decimal Token & Code Existence):
    Constructor verifies tUsd8Address has bytecode and decimals() == 6;
    _safeTransferFrom verifies code.length > 0, return value, and balance delta.
  INV-8 (Self-Pay & Vault-Trap Prevention):
    Blocks zero addresses, payee == address(this), payee == payer, and
    agentPayInvoice paying msg.sender (agent self-pay).
  INV-9 (Cross-Function Reentrancy Lock):
    All external state-changing functions share nonReentrant (_status: 1 <-> 2).

EXACT REMIX DEPLOY SETTINGS & CONSTRUCTOR ARGUMENTS:
  - Compiler Version : 0.8.20 (recommended: 0.8.20+commit.a1b79de6)
  - EVM Version      : paris (Advanced Configurations -> avoids PUSH0/MCOPY issues)
  - Optimization     : Enabled, 200 runs
  - Constructor Arg  : tUsd8Address = 0x456569838f1d43009A91ebA4263147Afd7233483
================================================================================
*/

interface IERC20Minimal {
    function balanceOf(address account) external view returns (uint256);
    function allowance(address owner, address spender) external view returns (uint256);
    function transfer(address to, uint256 value) external returns (bool);
    function transferFrom(address from, address to, uint256 value) external returns (bool);
    function decimals() external view returns (uint8);
}

contract AevumGuardPay {
    uint8 public constant TOKEN_DECIMALS = 6;
    uint256 private constant _NOT_ENTERED = 1;
    uint256 private constant _ENTERED = 2;

    // Canonical QDay Aevum tUSD8 (6 decimals): 0x456569838f1d43009A91ebA4263147Afd7233483
    IERC20Minimal public immutable token;
    uint256 private _status = _NOT_ENTERED;

    modifier nonReentrant() {
        require(_status == _NOT_ENTERED, "REENTRANCY_LOCKED");
        _status = _ENTERED;
        _;
        _status = _NOT_ENTERED;
    }

    struct PayeeProfile {
        address settlementAddress;
        string displayName;
        bool active;
        uint64 updatedAt;
    }

    struct AgentSession {
        uint256 maxPerTx;
        uint256 totalBudget;
        uint256 spent;
        uint64 expiresAt;
        bool active;
    }

    mapping(bytes32 => PayeeProfile) public payees;
    mapping(address => bytes32) public addressToHandle;
    mapping(address => mapping(address => AgentSession)) public sessions;
    mapping(address => mapping(bytes32 => bool)) public settledInvoices;

    event PayeeRegistered(bytes32 indexed handleHash, address indexed settlementAddress, string displayName);
    event PayeeDeactivated(bytes32 indexed handleHash, address indexed settlementAddress);
    event SessionGranted(
        address indexed payer,
        address indexed agent,
        uint256 maxPerTx,
        uint256 totalBudget,
        uint64 expiresAt
    );
    event SessionRevoked(address indexed payer, address indexed agent, uint256 spentBeforeRevoke);
    event InvoiceSettled(
        bytes32 indexed invoiceId,
        address indexed payer,
        address indexed payee,
        address executor,
        bytes32 payeeHandleHash,
        uint256 amount,
        string memo
    );

    constructor(address tUsd8Address) {
        require(tUsd8Address != address(0), "ZERO_TOKEN_ADDRESS");
        require(tUsd8Address.code.length > 0, "TOKEN_NOT_CONTRACT");
        (bool ok, bytes memory data) = tUsd8Address.staticcall(
            abi.encodeWithSelector(IERC20Minimal.decimals.selector)
        );
        require(ok && data.length >= 32, "TOKEN_DECIMALS_MISSING");
        require(abi.decode(data, (uint8)) == TOKEN_DECIMALS, "INVALID_TOKEN_DECIMALS");
        token = IERC20Minimal(tUsd8Address);
    }

    /// @notice Register or update a Confirmation-of-Payee handle owned by msg.sender.
    function registerPayee(string calldata handle, string calldata displayName) external nonReentrant {
        uint256 handleLen = bytes(handle).length;
        uint256 nameLen = bytes(displayName).length;
        require(handleLen > 0 && handleLen <= 64, "INVALID_HANDLE_LENGTH");
        require(nameLen > 0 && nameLen <= 128, "INVALID_DISPLAY_NAME");

        bytes32 handleHash = keccak256(abi.encodePacked(handle));
        PayeeProfile storage existing = payees[handleHash];
        require(
            existing.settlementAddress == address(0) || existing.settlementAddress == msg.sender,
            "HANDLE_OWNED_BY_OTHER"
        );

        existing.settlementAddress = msg.sender;
        existing.displayName = displayName;
        existing.active = true;
        existing.updatedAt = uint64(block.timestamp);

        addressToHandle[msg.sender] = handleHash;
        emit PayeeRegistered(handleHash, msg.sender, displayName);
    }

    /// @notice Deactivate a payee's Confirmation-of-Payee handle.
    function deactivatePayee(string calldata handle) external nonReentrant {
        require(bytes(handle).length > 0 && bytes(handle).length <= 64, "INVALID_HANDLE_LENGTH");
        bytes32 handleHash = keccak256(abi.encodePacked(handle));
        PayeeProfile storage p = payees[handleHash];
        require(p.settlementAddress == msg.sender, "NOT_PAYEE_OWNER");
        require(p.active, "PAYEE_ALREADY_INACTIVE");

        p.active = false;
        p.updatedAt = uint64(block.timestamp);
        if (addressToHandle[msg.sender] == handleHash) {
            delete addressToHandle[msg.sender];
        }
        emit PayeeDeactivated(handleHash, msg.sender);
    }

    /// @notice Verify a payee address matches the claimed Confirmation-of-Payee handle.
    function verifyPayee(string calldata handle, address expectedPayee)
        external
        view
        returns (bool confirmed, string memory displayName)
    {
        if (bytes(handle).length == 0 || expectedPayee == address(0)) {
            return (false, "");
        }
        bytes32 handleHash = keccak256(abi.encodePacked(handle));
        PayeeProfile storage p = payees[handleHash];
        confirmed = p.active && p.settlementAddress == expectedPayee;
        displayName = confirmed ? p.displayName : "";
    }

    /// @notice Return full Confirmation-of-Payee record for UI/auditor inspection.
    function getPayeeDetails(string calldata handle)
        external
        view
        returns (address settlementAddress, string memory displayName, bool active, uint64 updatedAt)
    {
        bytes32 handleHash = keccak256(abi.encodePacked(handle));
        PayeeProfile storage p = payees[handleHash];
        return (p.settlementAddress, p.displayName, p.active, p.updatedAt);
    }

    /// @notice Grant or replace a scoped spending session for an autonomous agent / hot key.
    function grantAgentSession(
        address agent,
        uint256 maxPerTx,
        uint256 totalBudget,
        uint64 durationSeconds
    ) external nonReentrant {
        require(agent != address(0), "ZERO_AGENT_ADDRESS");
        require(agent != msg.sender, "SELF_DELEGATION_UNNECESSARY");
        require(agent != address(this), "INVALID_AGENT_VAULT");
        require(maxPerTx > 0 && totalBudget >= maxPerTx, "INVALID_BUDGET_BOUNDS");
        require(durationSeconds > 0 && durationSeconds <= 30 days, "INVALID_DURATION");

        AgentSession storage prev = sessions[msg.sender][agent];
        if (prev.active) {
            emit SessionRevoked(msg.sender, agent, prev.spent);
        }

        uint64 expiresAt = uint64(block.timestamp + uint256(durationSeconds));
        sessions[msg.sender][agent] = AgentSession({
            maxPerTx: maxPerTx,
            totalBudget: totalBudget,
            spent: 0,
            expiresAt: expiresAt,
            active: true
        });
        emit SessionGranted(msg.sender, agent, maxPerTx, totalBudget, expiresAt);
    }

    /// @notice Instantly revoke an agent session (zero cooldown, immediate kill-switch).
    function revokeAgentSession(address agent) external nonReentrant {
        AgentSession storage s = sessions[msg.sender][agent];
        require(s.active, "SESSION_NOT_ACTIVE");
        s.active = false;
        emit SessionRevoked(msg.sender, agent, s.spent);
    }

    /// @notice Direct idempotent invoice payment by payer with optional Confirmation-of-Payee check.
    function payInvoice(
        bytes32 invoiceId,
        address payee,
        bytes32 expectedPayeeHandleHash,
        uint256 amount,
        string calldata memo
    ) external nonReentrant {
        _settle(msg.sender, msg.sender, invoiceId, payee, expectedPayeeHandleHash, amount, memo);
    }

    /// @notice Scoped delegated invoice payment executed by an authorized agent within budget & expiry.
    function agentPayInvoice(
        address payer,
        bytes32 invoiceId,
        address payee,
        bytes32 expectedPayeeHandleHash,
        uint256 amount,
        string calldata memo
    ) external nonReentrant {
        require(payer != address(0), "ZERO_PAYER_ADDRESS");
        require(payee != msg.sender, "AGENT_CANNOT_BE_PAYEE");

        AgentSession storage s = sessions[payer][msg.sender];
        require(s.active, "SESSION_INACTIVE_OR_REVOKED");
        require(block.timestamp <= s.expiresAt, "SESSION_EXPIRED");
        require(amount > 0, "ZERO_AMOUNT");
        require(amount <= s.maxPerTx, "EXCEEDS_MAX_PER_TX");
        require(s.spent + amount <= s.totalBudget, "EXCEEDS_TOTAL_BUDGET");

        s.spent += amount;
        _settle(payer, msg.sender, invoiceId, payee, expectedPayeeHandleHash, amount, memo);
    }

    function _settle(
        address payer,
        address executor,
        bytes32 invoiceId,
        address payee,
        bytes32 expectedPayeeHandleHash,
        uint256 amount,
        string calldata memo
    ) internal {
        require(invoiceId != bytes32(0), "EMPTY_INVOICE_ID");
        require(payee != address(0), "ZERO_PAYEE_ADDRESS");
        require(payee != address(this), "INVALID_PAYEE_VAULT");
        require(payee != payer, "SELF_PAYMENT_NOT_ALLOWED");
        require(amount > 0, "ZERO_AMOUNT");
        require(bytes(memo).length <= 256, "MEMO_TOO_LONG");
        require(!settledInvoices[payer][invoiceId], "INVOICE_ALREADY_SETTLED");

        if (expectedPayeeHandleHash != bytes32(0)) {
            PayeeProfile storage p = payees[expectedPayeeHandleHash];
            require(p.active && p.settlementAddress == payee, "CONFIRMATION_OF_PAYEE_FAILED");
        }

        require(token.balanceOf(payer) >= amount, "INSUFFICIENT_TOKEN_BALANCE");
        require(token.allowance(payer, address(this)) >= amount, "INSUFFICIENT_TOKEN_ALLOWANCE");

        settledInvoices[payer][invoiceId] = true;
        _safeTransferFrom(payer, payee, amount);
        emit InvoiceSettled(invoiceId, payer, payee, executor, expectedPayeeHandleHash, amount, memo);
    }

    function _safeTransferFrom(address from, address to, uint256 value) internal {
        require(address(token).code.length > 0, "TOKEN_NOT_CONTRACT");
        uint256 balBefore = token.balanceOf(to);
        (bool ok, bytes memory data) = address(token).call(
            abi.encodeWithSelector(IERC20Minimal.transferFrom.selector, from, to, value)
        );
        require(
            ok && (data.length == 0 || (data.length >= 32 && abi.decode(data, (bool)))),
            "TUSD8_TRANSFER_FAILED"
        );
        uint256 balAfter = token.balanceOf(to);
        require(balAfter >= balBefore + value, "SHORT_TOKEN_DELIVERY");
    }

    /// @notice Remaining session cap (ignores token balance/allowance).
    function remainingBudget(address payer, address agent) public view returns (uint256) {
        AgentSession storage s = sessions[payer][agent];
        if (!s.active || block.timestamp > s.expiresAt || s.spent >= s.totalBudget) {
            return 0;
        }
        return s.totalBudget - s.spent;
    }

    /// @notice Effective spendable budget = min(remainingBudget, payer allowance, payer balance).
    function spendableBudget(address payer, address agent) external view returns (uint256) {
        uint256 rem = remainingBudget(payer, agent);
        if (rem == 0) return 0;
        uint256 allow = token.allowance(payer, address(this));
        uint256 bal = token.balanceOf(payer);
        uint256 cap = allow < bal ? allow : bal;
        return rem < cap ? rem : cap;
    }
}
