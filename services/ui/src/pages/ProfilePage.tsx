import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { ComputeType, GoalType } from '../types';
import {
  UserCheck,
  Laptop,
  Cpu,
  Server,
  Rocket,
  Briefcase,
  GraduationCap,
  Plus,
  X,
  Save,
  CheckCircle,
} from 'lucide-react';

export const ProfilePage: React.FC = () => {
  const { profile, refreshProfile } = useAuth();

  const [skills, setSkills] = useState<string[]>([]);
  const [newSkill, setNewSkill] = useState('');
  const [hoursPerWeek, setHoursPerWeek] = useState(20);
  const [weeksAvailable, setWeeksAvailable] = useState(12);
  const [teamSize, setTeamSize] = useState(1);
  const [compute, setCompute] = useState<ComputeType>('laptop');
  const [goal, setGoal] = useState<GoalType>('startup');
  const [interests, setInterests] = useState<string[]>([]);
  const [newInterest, setNewInterest] = useState('');

  const [isSaving, setIsSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (profile) {
      setSkills(profile.skills || []);
      setHoursPerWeek(profile.hours_per_week ?? 20);
      setWeeksAvailable(profile.weeks_available ?? 12);
      setTeamSize(profile.team_size ?? 1);
      setCompute(profile.compute || 'laptop');
      setGoal(profile.goal || 'startup');
      setInterests(profile.interests || []);
    }
  }, [profile]);

  const addSkill = () => {
    if (newSkill.trim() && !skills.includes(newSkill.trim())) {
      setSkills([...skills, newSkill.trim()]);
      setNewSkill('');
    }
  };

  const removeSkill = (skill: string) => {
    setSkills(skills.filter((s) => s !== skill));
  };

  const addInterest = () => {
    if (newInterest.trim() && !interests.includes(newInterest.trim())) {
      setInterests([...interests, newInterest.trim()]);
      setNewInterest('');
    }
  };

  const removeInterest = (interest: string) => {
    setInterests(interests.filter((i) => i !== interest));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setError(null);
    setSavedSuccess(false);

    try {
      await api.updateProfile({
        skills,
        hours_per_week: Number(hoursPerWeek),
        weeks_available: Number(weeksAvailable),
        team_size: Number(teamSize),
        compute,
        goal,
        interests,
      });
      await refreshProfile();
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
    } catch (err: any) {
      setError(err.message || 'Failed to save profile');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-extrabold text-white tracking-tight flex items-center gap-3">
          <UserCheck className="w-8 h-8 text-emerald-400" />
          <span>Profile & Capabilities Setup</span>
        </h1>
        <p className="text-slate-400 text-sm mt-1">
          Idea Validator calibrates its feasibility, execution, and scoping algorithms against your team constraints.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-8">
        {savedSuccess && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-sm flex items-center gap-2">
            <CheckCircle className="w-5 h-5" />
            <span>Profile successfully updated and synchronized with validation engines!</span>
          </div>
        )}

        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-sm">
            {error}
          </div>
        )}

        {/* 1. Goal Preset */}
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6">
          <h2 className="text-base font-bold text-white mb-2">Primary Objective & Preset</h2>
          <p className="text-xs text-slate-400 mb-4">
            Select the weighting preset that will evaluate your ideas.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {[
              {
                id: 'startup',
                title: 'Early-Stage Startup',
                icon: Rocket,
                desc: 'Focus on demand urgency, monetization, and addressable market size.',
              },
              {
                id: 'portfolio',
                title: 'Portfolio Showcase',
                icon: Briefcase,
                desc: 'Focus on technical depth, impressive demos, and personal branding.',
              },
              {
                id: 'course_project',
                title: 'Course / Academic Project',
                icon: GraduationCap,
                desc: 'Focus on deadline feasibility, rubric adherence, and technical scope.',
              },
            ].map((item) => {
              const Icon = item.icon;
              const isSelected = goal === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setGoal(item.id as GoalType)}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    isSelected
                      ? 'border-emerald-500 bg-emerald-500/10 shadow-lg shadow-emerald-500/10'
                      : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
                  }`}
                >
                  <Icon className={`w-6 h-6 mb-2 ${isSelected ? 'text-emerald-400' : 'text-slate-400'}`} />
                  <div className="font-bold text-sm text-white">{item.title}</div>
                  <div className="text-xs text-slate-400 mt-1">{item.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* 2. Compute Constraints */}
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6">
          <h2 className="text-base font-bold text-white mb-2">Available Compute Environment</h2>
          <p className="text-xs text-slate-400 mb-4">
            Used to evaluate technical feasibility and model training or inference viability.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {[
              { id: 'laptop', title: 'Local Laptop / CPU', icon: Laptop, desc: 'Lightweight models, SaaS APIs, no fine-tuning.' },
              { id: 'free_gpu', title: 'Free GPU (Colab/Kaggle)', icon: Cpu, desc: 'Lightweight training, LoRA, quantization experiments.' },
              { id: 'paid', title: 'Paid Cloud GPU / Cluster', icon: Server, desc: 'Dedicated A100/H100 clusters, distributed fine-tuning.' },
            ].map((item) => {
              const Icon = item.icon;
              const isSelected = compute === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setCompute(item.id as ComputeType)}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    isSelected
                      ? 'border-emerald-500 bg-emerald-500/10 shadow-lg shadow-emerald-500/10'
                      : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
                  }`}
                >
                  <Icon className={`w-6 h-6 mb-2 ${isSelected ? 'text-emerald-400' : 'text-slate-400'}`} />
                  <div className="font-bold text-sm text-white">{item.title}</div>
                  <div className="text-xs text-slate-400 mt-1">{item.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* 3. Availability & Team Size */}
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6">
          <h2 className="text-base font-bold text-white mb-4">Bandwidth & Team Sizing</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
                Hours Per Week: {hoursPerWeek} hrs
              </label>
              <input
                type="range"
                min={1}
                max={80}
                value={hoursPerWeek}
                onChange={(e) => setHoursPerWeek(Number(e.target.value))}
                className="w-full accent-emerald-500"
              />
              <div className="flex justify-between text-[11px] text-slate-500 mt-1">
                <span>1 hr</span>
                <span>40 hrs (FT)</span>
                <span>80 hrs</span>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
                Weeks Available
              </label>
              <input
                type="number"
                min={1}
                max={52}
                value={weeksAvailable}
                onChange={(e) => setWeeksAvailable(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
                Team Size (Members)
              </label>
              <input
                type="number"
                min={1}
                max={20}
                value={teamSize}
                onChange={(e) => setTeamSize(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              />
            </div>
          </div>
        </div>

        {/* 4. Skills & Interests */}
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 space-y-6">
          <div>
            <h2 className="text-base font-bold text-white mb-1">Team Skills (JSON Array)</h2>
            <p className="text-xs text-slate-400 mb-3">Add programming languages, frameworks, and domain expertise.</p>
            <div className="flex gap-2 mb-3">
              <input
                type="text"
                value={newSkill}
                onChange={(e) => setNewSkill(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addSkill(); } }}
                placeholder="e.g. Python, PyTorch, React, Postgres"
                className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              />
              <button
                type="button"
                onClick={addSkill}
                className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-xl text-sm font-semibold flex items-center gap-1.5 transition-colors"
              >
                <Plus className="w-4 h-4" />
                <span>Add</span>
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {skills.map((skill) => (
                <span
                  key={skill}
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-950 text-emerald-400 border border-slate-800 text-xs font-medium"
                >
                  <span>{skill}</span>
                  <button type="button" onClick={() => removeSkill(skill)} className="hover:text-rose-400">
                    <X className="w-3.5 h-3.5" />
                  </button>
                </span>
              ))}
              {skills.length === 0 && <span className="text-xs text-slate-500 italic">No skills added yet.</span>}
            </div>
          </div>

          <div className="border-t border-slate-800 pt-5">
            <h2 className="text-base font-bold text-white mb-1">Target Domain Interests (JSON Array)</h2>
            <p className="text-xs text-slate-400 mb-3">Industries and topics you want to build in.</p>
            <div className="flex gap-2 mb-3">
              <input
                type="text"
                value={newInterest}
                onChange={(e) => setNewInterest(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addInterest(); } }}
                placeholder="e.g. Developer Tools, B2B Fintech, Healthcare AI"
                className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              />
              <button
                type="button"
                onClick={addInterest}
                className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-xl text-sm font-semibold flex items-center gap-1.5 transition-colors"
              >
                <Plus className="w-4 h-4" />
                <span>Add</span>
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {interests.map((interest) => (
                <span
                  key={interest}
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-950 text-sky-400 border border-slate-800 text-xs font-medium"
                >
                  <span>{interest}</span>
                  <button type="button" onClick={() => removeInterest(interest)} className="hover:text-rose-400">
                    <X className="w-3.5 h-3.5" />
                  </button>
                </span>
              ))}
              {interests.length === 0 && <span className="text-xs text-slate-500 italic">No interests added yet.</span>}
            </div>
          </div>
        </div>

        {/* Save button */}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isSaving}
            className="flex items-center gap-2 px-6 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-sm shadow-xl shadow-emerald-500/20 disabled:opacity-50 transition-all"
          >
            <Save className="w-4 h-4" />
            <span>{isSaving ? 'Saving Profile...' : 'Save Profile Settings'}</span>
          </button>
        </div>
      </form>
    </div>
  );
};
