import type { PredictionRead } from '../../api/models';
import { FactGrid, SectionHeading, StatusPill, humanize } from '../../components/ui/primitives';

interface Props {
  prediction: PredictionRead;
}

const STATUS_TONE = { COMPLETED: 'green', FAILED: 'red', PENDING: 'blue' } as const;
const when = (iso: string) => new Date(iso).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' });

export function PredictionMetadata({ prediction }: Props) {
  return (
    <section>
      <SectionHeading>About this forecast</SectionHeading>
      <FactGrid
        columns={4}
        items={[
          { label: 'Requested', value: when(prediction.requested_at) },
          { label: 'Completed', value: prediction.completed_at ? when(prediction.completed_at) : 'Pending' },
          {
            label: 'Status',
            value: (
              <StatusPill tone={STATUS_TONE[prediction.status as keyof typeof STATUS_TONE] ?? 'grey'}>
                {humanize(prediction.status)}
              </StatusPill>
            ),
          },
          { label: 'Model version', value: prediction.model_version || 'Unknown' },
        ]}
      />
    </section>
  );
}
