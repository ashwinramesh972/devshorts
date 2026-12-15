import {AbsoluteFill, Audio, Sequence, staticFile} from 'remotion';
import {Background} from './components/Background';
import {BrandHeader} from './components/BrandHeader';
import {Captions} from './components/Captions';
import {HookOpening} from './components/HookOpening';
import {SceneShell} from './components/SceneShell';
import {SCENES} from './Short';
import {CodeScene} from './components/CodeScene';
import {BG, SANS, sec, setLayout} from './theme';

/**
 * 16:9 long video (lessons). The same scene components as the Shorts, laid out for landscape, plus chapter
 * cards and the end-of-lesson assignment. Each scene's title strip shows the chapter it belongs to.
 */
export const Long = ({script, brand, timeline, scenes, words, captions, audio}) => {
  setLayout('long');
  const accent = script.accent;
  const withHeading = (scene) => ({...script, title: scene.heading || script.title});
  return (
    <AbsoluteFill style={{background: BG, fontFamily: SANS}}>
      <Background accent={accent} />

      <Sequence durationInFrames={sec(timeline.hook_end)} name="Cold open">
        <HookOpening script={script} words={words} firstScene={scenes[0]}
          Scene={scenes[0] ? SCENES[scenes[0].type] || CodeScene : null} />
      </Sequence>

      {scenes.map((scene) => {
        const Scene = SCENES[scene.type] || CodeScene;
        return (
          <Sequence key={scene.index} from={sec(scene.start)} durationInFrames={sec(scene.end - scene.start)}
            name={`Scene ${scene.index} (${scene.type})`}>
            <SceneShell first={scene.index === 0}>
              <Scene scene={scene} script={withHeading(scene)} />
            </SceneShell>
          </Sequence>
        );
      })}

      <Captions captions={captions} words={words} hookEnd={script.hook_text ? 0 : timeline.hook_end} accent={accent} />
      <BrandHeader script={script} brand={brand} duration={timeline.duration} />
      {audio ? <Audio src={staticFile(audio)} /> : null}
    </AbsoluteFill>
  );
};
