import {Composition} from 'remotion';
import {Short} from './Short';
import {Long} from './Long';
import {FPS} from './theme';
import sample from './sample-props.json';

// Python (src/render_remotion.py) passes the real props; sample-props.json is only for `npm run studio`.
const duration = ({props}) => ({durationInFrames: Math.ceil(props.timeline.duration * FPS)});

export const Root = () => (
  <>
    <Composition id="Short" component={Short} fps={FPS} width={1080} height={1920}
      durationInFrames={Math.ceil(sample.timeline.duration * FPS)} defaultProps={sample} calculateMetadata={duration} />
    <Composition id="Long" component={Long} fps={FPS} width={1920} height={1080}
      durationInFrames={Math.ceil(sample.timeline.duration * FPS)} defaultProps={sample} calculateMetadata={duration} />
  </>
);
