from django.core.management.base import BaseCommand

from apps.maintenance import ml


class Command(BaseCommand):
    help = ('Optionally train an experimental fault-risk model from this gym\'s own history. It refuses unless there is enough '
            'varied data and it beats a no-skill baseline on a later period. The rules-based score is never replaced.')

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Evaluate and report, but do not save a model')
        parser.add_argument('--apply', action='store_true', help='After a successful training run, store the experimental score on the latest assessments')
        parser.add_argument('--min-samples', type=int, default=200)
        parser.add_argument('--min-auc', type=float, default=0.70)

    def handle(self, *args, **opts):
        gate = ml.Gate(min_samples=opts['min_samples'], min_auc=opts['min_auc'])
        result = ml.train(gate, save=not opts['dry_run'])
        if result.status == 'refused':
            self.stdout.write(self.style.WARNING('No model was trained. The rule-based risk score (rules-v1) stays in use.'))
            for r in result.reasons:
                self.stdout.write(f'  - {r}')
            if result.metrics:
                self.stdout.write(f'  Data seen: {result.metrics}')
            return
        m = result.metrics
        self.stdout.write(self.style.SUCCESS(f'Model passed its checks: AUC {m["test_auc"]} on {m["test_rows"]} unseen snapshots from {m["holdout_starts"]} onward.'))
        self.stdout.write(f'  Standardised coefficients: {m["standardised_coefficients"]}')
        if opts['dry_run']:
            self.stdout.write('  Dry run: nothing saved.')
        elif opts['apply']:
            n = ml.score_now()
            self.stdout.write(self.style.SUCCESS(f'Experimental score stored on {n} machine(s). It is labelled experimental and does not change risk levels.'))
        else:
            self.stdout.write(f'  Saved to {result.model_path}. Run again with --apply to attach experimental scores.')
