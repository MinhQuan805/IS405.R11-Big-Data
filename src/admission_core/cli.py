"""CLI: python -m admission_core <lệnh>."""
import argparse
import json

from admission_core.config import load_config


def main(argv=None):
    """python -m admission_core [--config PATH] {clean,data,train,run,serve}.

    Lệnh:
        clean: Cleaner (Spark): data-raw/ -> lakehouse/silver/, in báo cáo kiểm toán làm sạch.
        data: Modeler (Spark): Silver -> Gold (phổ điểm, phạm vi, nhãn cutoff_rank, Trends, đặc trưng).
        train: Modeler: chọn đặc trưng, tinh chỉnh, kiểm định theo năm, cổng chất lượng, phát hành; in tóm tắt.
        run: clean, data rồi train.
        serve: Khởi chạy HTTP API (--host, --port).

    Args:
        argv: danh sách đối số dòng lệnh. None thì dùng sys.argv.

    Returns:
        
        None. Kết quả (trừ serve) được in ra dạng JSON.
    """
    parser = argparse.ArgumentParser(prog="admission_core", description="Pipeline Spark dự báo xác suất trúng tuyển")
    parser.add_argument("--config", default=None, help="Đường dẫn pipeline.yaml")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("clean", help="Cleaner: data-raw -> lakehouse/silver")
    commands.add_parser("data", help="Modeler: lakehouse/silver -> lakehouse/gold")
    commands.add_parser("train", help="chọn đặc trưng, kiểm định theo năm, cổng chất lượng, phát hành")
    commands.add_parser("run", help="clean + data + train")
    serve = commands.add_parser("serve", help="khởi chạy API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    config = load_config(args.config)

    if args.command == "serve":
        from admission_core.api import serve as run_server
        run_server(config, args.host, args.port)
        return
    if args.command == "clean":
        from admission_core.cleaner.run import run_cleaner
        print(json.dumps(run_cleaner(config), ensure_ascii=False, indent=2, default=str))
        return
    from admission_core.cleaner.run import run_cleaner
    from admission_core.modeler.data import run_modeler_data
    from admission_core.modeler.run import run_training
    if args.command == "data":
        result = run_modeler_data(config)
    elif args.command == "train":
        result = run_training(config)
        result = {key: result.get(key) for key in ("features", "quality_gate", "release", "seconds")}
    else:
        clean = run_cleaner(config)
        data = run_modeler_data(config)
        training = run_training(config)
        result = {"clean_seconds": clean.get("seconds"), "data": data, "quality_gate": training["quality_gate"],
                  "release": training.get("release")}
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
