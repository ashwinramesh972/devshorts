import {AbsoluteFill, Audio, Sequence, staticFile} from 'remotion';
import {Background} from './components/Background';
import {BrandHeader} from './components/BrandHeader';
import {Captions} from './components/Captions';
import {HookOpening} from './components/HookOpening';
import {SceneShell} from './components/SceneShell';
import {CodeScene} from './components/CodeScene';
import {CompareScene} from './components/CompareScene';
import {TextScene} from './components/TextScene';
import {AlertScene} from './components/AlertScene';
import {GraphScene} from './components/GraphScene';
import {LogsScene} from './components/LogsScene';
import {TerminalScene} from './components/TerminalScene';
import {QuizScene} from './components/QuizScene';
import {RaceScene} from './components/RaceScene';
import {BG, SANS, sec, setLayout} from './theme';
import {ChapterScene} from './components/ChapterScene';
import {AssignmentScene} from './components/AssignmentScene';
import {LoopFade} from './components/LoopFade';

export const SCENES = {chapter: ChapterScene, assignment: AssignmentScene, code: CodeScene, compare: CompareScene, text: TextScene, alert: AlertScene,
  graph: GraphScene, logs: LogsScene, terminal: TerminalScene, quiz: QuizScene, race: RaceScene};

export const Short = ({script, brand, timeline, scenes, words, captions, audio}) => {
  setLayout('short');
  const accent = script.accent;
  return (
    <AbsoluteFill style={{background: BG, fontFamily: SANS}}>
      <Background accent={accent} />

      <Sequence durationInFrames={sec(timeline.hook_end)} name="Hook">
        <HookOpening script={script} words={words} firstScene={scenes[0]}
          Scene={scenes[0] ? SCENES[scenes[0].type] || CodeScene : null} />
      </Sequence>

      {scenes.map((scene) => {
        const Scene = SCENES[scene.type] || CodeScene;
        return (
          <Sequence
            key={scene.index}
            from={sec(scene.start)}
            durationInFrames={sec(scene.end - scene.start)}
            name={`Scene ${scene.index} (${scene.type})`}
          >
            <SceneShell first={scene.index === 0}>{/* scene 1 continues from the hook - no entrance */}
              <Scene scene={scene} script={script} />
            </SceneShell>
          </Sequence>
        );
      })}

      {/* with a headline on screen, the spoken hook still gets captions */}
      <Captions captions={captions} words={words} hookEnd={script.hook_text ? 0 : timeline.hook_end} accent={accent} />
      <LoopFade accent={accent} />
      <BrandHeader script={script} brand={brand} duration={timeline.duration} />
      {audio ? <Audio src={staticFile(audio)} /> : null}
    </AbsoluteFill>
  );
};
