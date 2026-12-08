"""Explicit scoped local governance writes; never exposed by the MCP server."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from supporting_modules import guarded_operations as tx
from supporting_modules import operation_guard as guard
from supporting_modules import source_promotion as promotion
from supporting_modules import intake_transition as intake


def load(path, maximum=tx.MAX_ARTIFACT):
    data = Path(path).read_bytes()
    return guard.decode(data, maximum)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "execute", "inspect", "recover"])
    parser.add_argument("--instance", type=Path, required=True)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--kind", choices=["SOURCE_PROMOTION", "INTAKE_TRANSITION"], default="SOURCE_PROMOTION")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--operation-id")
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--json", required=True, action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action in {"preview", "execute"}:
            if args.request is None or args.operation_id or args.manifest_sha256:
                raise tx.OperationError("The operation request and exact action arguments are required")
            planner = promotion.plan_promotion if args.kind == "SOURCE_PROMOTION" else intake.plan_transition
            plan = planner(args.instance, load(args.request))
            if args.action == "preview":
                if args.approval is not None:
                    raise tx.OperationError("Preview does not consume an approval declaration")
                result = {"status": "PREVIEW_ONLY", "executionAuthorized": False, "planSha256": plan["planSha256"],
                          "operationId": plan["payload"]["operationId"], "requiredPaths": plan["payload"]["requiredPaths"],
                          "writes": plan["payload"]["writes"],
                          "facts": {key: value for key, value in plan["payload"]["facts"].items() if key not in {"request", "initialControlPlane"}}}
            else:
                if args.approval is None:
                    raise tx.OperationError("Exact scoped approval is required")
                approval = load(args.approval, guard.MAX_METADATA_BYTES)
                prepared = tx.prepare(args.instance, plan, approval)
                # Re-read the trusted declaration at the actual mutation boundary.
                result = tx.commit(args.instance, prepared["operationId"], prepared["manifestSha256"], load(args.approval, guard.MAX_METADATA_BYTES))
        else:
            if args.request is not None or args.operation_id is None or args.manifest_sha256 is None:
                raise tx.OperationError("Exact prepared operation and manifest identity are required")
            if args.action == "inspect":
                if args.approval is not None:
                    raise tx.OperationError("Inspection does not consume mutation authority")
                result = tx.inspect(args.instance, args.operation_id, args.manifest_sha256)
            else:
                if args.approval is None:
                    raise tx.OperationError("A current bounded recovery instruction is required")
                result = tx.recover(args.instance, args.operation_id, args.manifest_sha256, load(args.approval, guard.MAX_METADATA_BYTES))
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (ValueError, OSError, TypeError, KeyError):
        print(json.dumps({"status": "REFUSED", "message": "Governed write refused: invalid, changed, incomplete or unauthorized operation; retained prepared evidence must be inspected"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
