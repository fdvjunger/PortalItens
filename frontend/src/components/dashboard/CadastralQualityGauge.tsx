import { Box, Typography } from '@mui/material';
import { coverageColor, stepTokens } from '../../theme/tokens';

interface CadastralQualityGaugeProps {
  value: number;
  size?: number;
}

export default function CadastralQualityGauge({ value, size = 200 }: CadastralQualityGaugeProps) {
  const clamped = Math.max(0, Math.min(100, value));
  const height = Math.round(size * 0.62);
  const cx = size / 2;
  const cy = size / 2 + height * 0.08;
  const radius = size * 0.38;
  const needleLength = radius * 0.88;
  const needleAngle = Math.PI + (clamped / 100) * Math.PI;
  const needleX = cx + needleLength * Math.cos(needleAngle);
  const needleY = cy + needleLength * Math.sin(needleAngle);
  const valueColor = coverageColor(clamped);

  const arcPath = `
    M ${cx - radius} ${cy}
    A ${radius} ${radius} 0 0 1 ${cx + radius} ${cy}
  `;

  return (
    <Box
      sx={{
        width: size,
        minWidth: size,
        textAlign: 'center',
        color: '#fff',
      }}
      aria-label={`Qualidade cadastral geral ${clamped.toFixed(1)} por cento`}
    >
      <Box component="svg" viewBox={`0 0 ${size} ${height}`} sx={{ width: size, height, display: 'block' }}>
        <defs>
          <linearGradient id="cadastralGaugeGradient" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor={stepTokens.error} />
            <stop offset="45%" stopColor={stepTokens.warning} />
            <stop offset="100%" stopColor={stepTokens.success} />
          </linearGradient>
        </defs>

        {/* Trilho de fundo */}
        <path
          d={arcPath}
          fill="none"
          stroke="rgba(255,255,255,0.2)"
          strokeWidth={10}
          strokeLinecap="round"
        />

        {/* Arco colorido */}
        <path
          d={arcPath}
          fill="none"
          stroke="url(#cadastralGaugeGradient)"
          strokeWidth={10}
          strokeLinecap="round"
        />

        {/* Marcadores 0 / 50 / 100 */}
        {[0, 50, 100].map((tick) => {
          const angle = Math.PI + (tick / 100) * Math.PI;
          const inner = radius - 14;
          const outer = radius + 2;
          return (
            <line
              key={tick}
              x1={cx + inner * Math.cos(angle)}
              y1={cy + inner * Math.sin(angle)}
              x2={cx + outer * Math.cos(angle)}
              y2={cy + outer * Math.sin(angle)}
              stroke="rgba(255,255,255,0.55)"
              strokeWidth={1.5}
            />
          );
        })}

        {/* Ponteiro */}
        <circle cx={cx} cy={cy} r={5} fill="#fff" />
        <line
          x1={cx}
          y1={cy}
          x2={needleX}
          y2={needleY}
          stroke="#fff"
          strokeWidth={3}
          strokeLinecap="round"
        />
        <circle cx={cx} cy={cy} r={2.5} fill={valueColor} />
      </Box>

      <Typography
        variant="h4"
        sx={{
          mt: -0.5,
          fontWeight: 800,
          lineHeight: 1,
          color: valueColor,
          fontSize: { xs: '1.75rem', md: '2rem' },
        }}
      >
        {clamped.toFixed(1)}%
      </Typography>
      <Typography variant="caption" sx={{ color: 'rgba(255,255,255,0.85)', display: 'block', mt: 0.5 }}>
        Qualidade cadastral geral
      </Typography>
    </Box>
  );
}
