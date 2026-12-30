from phase6.trial import Trial

if __name__ == "__main__":
    Trial(
        dict(
            name="redoS3",
            method="S3",
            t="pilot",
            seed=6101091,
            rng=6120010,
            rep=1,
            cap=8,
            img="pilot/target/u.png",
            k=None,
        )
    ).solve()
